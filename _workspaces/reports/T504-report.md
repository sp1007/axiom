# T504 report — E13.1 FFI & C ABI breadth, native REQ-OWNER-008 codegen

## Summary
Native (hosted Windows x64) support for `REQ-OWNER-008` address introspection and fixed-address placement, plus native FFI
callback / by-value / opaque-handle tests. All compiler changes are in `compiler/lir/builder.ax` (MIR -> LIR lowering); no
change was needed in `compiler/target/x64` or `compiler/obj` (the existing isel/COFF/PE path already handles the generated
LIR, including calls to `KERNEL32.dll$...` imports).

### What was wrong (baseline `axiomc2`)
`tests/run/unsafe/oracle_ub/roundtrip_*.ax` crashed or printed wrong values natively:
1. `@addr(A) static` / `@addr(base + off) static|let` lower (MIR) to `*(A as *mut T)`; on a real image `A` is unmapped
   (constant addresses) or read-only image memory (`fn_addr(foo) + 0x100` is inside `.text`) -> access violation.
2. `fn_addr(isr)` / `isr as usize` / a function pointer taken from `@addr(0x2000_0000) fn isr` returned the real code
   address, not `A`.

### What was implemented (`compiler/lir/builder.ax`)
- **Fixed-address place backing** (`lb_scan_fixed_tmps`, `lb_cast_temp_is_addr_slot`, `lb_fixed_xlat`, `lb_fixed_back`,
  `lb_call_kernel32`): the pointer temp of a fixed place (int-to-pointer cast of a constant address >= 64 KiB, or the
  place temp of a block-scope `@addr(E)` binding) is recognised per function. Every *direct access* (load/store/field
  projection) first calls `VirtualQuery(A)`:
  - free or reserved only: reserve the touched 64 KiB blocks and commit the touched pages (`VirtualAlloc`), use `A`;
  - committed and writable (live static, stack or heap object): use `A` itself (real overlay, aliasing works);
  - committed but not writable (the image's `.text` / `.rdata`): use the shadow address `A + 2^40`, backed on demand,
    so overlays placed over code or constants never corrupt the image.
  Address-taking (`&place`, `static_addr`, `addr_of`, `address_of(v) as usize`) keeps the nominal address `A`
  (`static_addr(REG) == base + 0x100` holds), and still maps free memory so raw pointers derived from an overlay work.
- **`@addr(A) fn`** (`lb_fn_placed_addr`, `lb_fn_install_trampoline`): a function value (`fn_addr(f)`, `f as usize`, a
  function pointer) of a function placed at a literal address `A` is the constant `A`; the image maps an RWX page at `A`
  with a 12-byte trampoline `mov rax, <entry>; jmp rax`, so calling through the pointer works. Direct calls still use the
  real symbol.
- The detection of the block-scope place temp uses MIR local spans (HIR patterns carry no names): a TEMP whose span is the
  `@` token of the declaration and a USER local (the hidden `__ax_addr_<n>` slot) with exactly that span.

## Requirements covered -> tests
| Requirement | Tests |
|---|---|
| REQ-OWNER-008 (`fn_addr`, `static_addr`, `address_of(v) as usize`, `addr_of`, `@addr`/`@at` on `static`, `let`, `fn`; constant and `base + 0x100` addresses; round trip `fn_addr(isr) == 0x2000_0000usize`) | `tests/run/unsafe/addr_native/{fn_addr_placed_call,static_const_addr,dynamic_base_offset,overlay_shared,local_addr_stack,fixed_pages}.ax` (interp and native must agree; -O0 and -O1 checked), `tests/mir/unsafe/run_addr_intrinsics.ax`, `run_fixed_addr_dynamic.ax` |
| REQ-ABI-057, REQ-FFI-007, REQ-FFI-034, REQ-FFI-049..052 (C callbacks, reentrancy, callee-saved registers, shadow space) | `tests/run/ffi/callback_qsort.ax`, `callback_reentrant.ax`, `tests/ffi/win64_abi_oracle/*` (T503: 1..8 args, every callback direction, 20 by-value structs) |
| REQ-ABI-011, REQ-RES-134 (`@repr(transparent)` of integer/pointer classes) | `tests/run/ffi/repr_transparent_abi.ax` |
| REQ-ABI-009/038, REQ-FFI-025 (`@repr(C)` layout, by-value return, `sret`) | `tests/run/ffi/struct_by_value_c.ax` (8-byte `div` in RAX, 16-byte `lldiv` through the hidden pointer), `repr_c_struct.ax`, T503 layout oracle |
| REQ-FFI-025/026/028, REQ-ABI-053 (opaque handle behind `*mut`, foreign pointer round trip, `extern "C" fn` pointer identity) | `tests/run/ffi/opaque_handle.ax` |

## Deferred (with reasons)
| Item | Reason / file needed |
|---|---|
| `@repr(transparent)` wrapper of `f32`/`f64` passed and returned in XMM0 (REQ-ABI-011 float class) | Classification lives in `compiler/abi/win64.ax` (`win64_classify_ex`), outside this task's paths. The type already carries the HIR struct (`AxType.def`), so the fix is a ~30 line "unwrap transparent struct" step there; the call site and the definition side must change together. Integer and pointer wrappers already match their inner class (tested). |
| Rejecting non-FFI-safe types on `extern "C"` signatures (`AX_FFI_BAD_TYPE`, closures, `dyn`, `Repr.Axiom` structs, `AX_FFI_CAPTURING_CLOSURE_CALLBACK`, `AX_FFI_GENERIC_EXPORT`, `AX_FFI_UNKNOWN_ABI`), `@abi(stable)` signature checking, `AX_FFI_INVALID_TRANSPARENT` | These are typeck / attribute checks (`compiler/types`, `compiler/typeck`, `compiler/abi/stability`), outside the paths. The backend only sees checked types. |
| `extern type Name;` opaque foreign types | The resolver does not register the name (`AX_NAME_UNRESOLVED` on `*mut Name`); frontend work. The zero-sized `@repr(C)` marker struct form works and is tested. |
| Bodyless `@addr(A) unsafe extern "C" fn rom_fn(...)` overlay call (AXS-UNS-023(c)) | The parser rejects a bodyless module-level `fn` and an `@addr` on an `extern` block item (`AX_ADDR_BAD_ARGS`); parser/HIR work. The LIR side is trivial once HIR delivers it (indirect call through the constant). |
| Non-literal item-scope `@addr(CONST + 0x40) fn` placement | `lb_fn_placed_addr` only reads an integer literal of the hidden `const __ax_addr_<n>`; such a function keeps its real address. Placed *statics* of any constant expression are fine (the address is the MIR constant). |
| Raw-pointer access through a nominal address that lies in read-only image memory | A dynamic overlay of `.text`/`.rdata` (`@addr(fn_addr(foo) + 0x100)`) is redirected to shadow memory for direct accesses only. A raw pointer derived from `address_of_mut(REG)` still points at the nominal (read-only) address. Constant overlays and overlays of writable memory alias exactly. |

## native-after directive
The coordinator added `tests/run/unsafe/oracle_ub/roundtrip_{fn_addr,static_const_addr,dynamic_base_offset,overlay_shared}.ax` to the paths; the
`// native-after: T504` line was removed from each (nothing else changed). `grep -rn "native-after: T504" tests` prints nothing.
Run with `build-T504/axiomc2.exe` (the fixed-point build): interp, native -O0 and native -O1 all print the exact `// stdout:` line and exit 0 for all four.

## Results
Build (`python tools/build_axiomc.py --out build-T504`, seeded from the HEAD stage-2 compiler): STAGE1 OK, STAGE2 (O1) OK, STAGE3 (O1) OK,
`FIXED-POINT (O1) OK` (sha256 59fac7a1b9cd0b7f, axiomc2 == axiomc3), STAGE0-GUARD OK.

| Run | Result |
|---|---|
| `tests/run/unsafe/addr_native/*` x -O0/-O1 (manual, native) | 6/6 print the expected stdout, exit 0 (baseline: 5 of 6 crashed or printed wrong values) |
| axtest `--filter ffi/win64_abi_oracle --filter run/unsafe --filter mir/unsafe --filter run/ffi --filter abi/` | TOTAL 176 PASS 167 FAIL 1 SKIP 8; the one failure is `selfhost/abi/bundles_current.test` (stale generated bundle, see below) |
| `taskgate --task T504 -j 2` | own 39/39 PASS; affected 1309 results: 1290 PASS, 7 FAIL, 12 SKIP; smoke 57/57 PASS; archcheck clean (0 violations); WEAK-NATIVE 0 in own tests |

The 7 gate failures are not caused by this change:
- `selfhost/{abi,backend,driver,lir,obj_link_driver}/bundles_current.test`: the generated selfhost bundles embed `compiler/lir/builder.ax`, so they are stale in the main tree. `taskctl snapshot` / `accept` regenerate them (harness-owned; not edited here).
- `std/async/waker/check_waker_bundles.test`: bundles out of date because of the other task's uncommitted `std/async` edits (T449c).
- `perf/p11_executor_interp_tick/qa_pool_timers_nested_wheel.ax [interp]`: 300 s interpreter timeout under heavy machine load (the T449c snapshot was running the same test); interp-only, nothing native or LIR involved.

## Files changed
- tests/run/unsafe/oracle_ub/roundtrip_fn_addr.ax
- tests/run/unsafe/oracle_ub/roundtrip_static_const_addr.ax
- tests/run/unsafe/oracle_ub/roundtrip_dynamic_base_offset.ax
- tests/run/unsafe/oracle_ub/roundtrip_overlay_shared.ax
- compiler/lir/builder.ax
- compiler/types/types.ax
- compiler/driver/pipeline.ax
- tests/run/ffi/callback_qsort.ax
- tests/run/ffi/callback_reentrant.ax
- tests/run/ffi/opaque_handle.ax
- tests/run/ffi/repr_transparent_abi.ax
- tests/run/ffi/struct_by_value_c.ax
- tests/run/unsafe/addr_native/fn_addr_placed_call.ax
- tests/run/unsafe/addr_native/static_const_addr.ax
- tests/run/unsafe/addr_native/dynamic_base_offset.ax
- tests/run/unsafe/addr_native/overlay_shared.ax
- tests/run/unsafe/addr_native/local_addr_stack.ax
- tests/run/unsafe/addr_native/fixed_pages.ax
- tests/run/unsafe/addr_native/qa_page_block_edges.ax
- tests/run/unsafe/addr_native/qa_text_overlay_intact.ax
- tests/run/unsafe/addr_native/qa_overlay_loop.ax
- tests/run/unsafe/addr_native/qa_placement_init.ax
- tests/run/unsafe/addr_native/qa_freestanding_direct.py
- tests/run/unsafe/addr_native/qa_freestanding_direct.test

## Round 1 (QA F1)
The coordinator extended the task's paths with `compiler/types/types.ax` and `compiler/driver/pipeline.ax`, resolving the earlier BLOCKED. The profile cannot reach `compiler/lir`
otherwise (`lir_lower_ext_opt` is called from `compiler/backend/session.ax` without it; `static mut` is rejected by axiom0), so it travels on the `TypeInterner` the builder already receives.

Applied to the main tree (12 changed lines in 3 files; the scratch patch was deleted in round 2):
- `compiler/types/types.ax`: `TypeInterner.fixed_unhosted: bool`, initialised `false` in `type_interner_init`;
- `compiler/driver/pipeline.ax`: at the start of `driver_emit_objmodel_filtered_ex` set `ctx.thir.interner.fixed_unhosted` to `eff_profile == FREESTANDING || KERNEL`
  (set there because `session_typeck_and_seed_mono` re-runs `thir_init`, which would reset an earlier assignment);
- `compiler/lir/builder.ax`: `lb_scan_fixed_tmps` returns at once and `lb_fn_placed_addr` returns 0 when the flag is set, so freestanding and kernel objects contain the plain direct
  accesses of HEAD (no `VirtualQuery`/`VirtualAlloc` imports, no trampoline, `@addr` fn keeps its real address). Hosted behaviour is unchanged.

What was run (main tree, `build-T504`, `taskgate` deliberately not run per the coordinator):
- `python tools/build_axiomc.py --out build-T504 --stage 2` (seeded from the HEAD stage-2 compiler): STAGE1 OK, STAGE2 (O1) OK, STAGE3 (O1) OK,
  `FIXED-POINT (O1) OK` (sha256 cbda45faa048ea0a, axiomc2 == axiomc3), STAGE0-GUARD OK.
- `qa_freestanding_direct.py` with that compiler: `QA-FREESTANDING PASS` (freestanding and kernel MMIO objects and a plain hosted object reference none of VirtualQuery/VirtualAlloc/KERNEL32).
- All 12 `tests/run/unsafe/addr_native/*.ax` (6 own, QA's `qa_overlay_loop`, `qa_page_block_edges`, `qa_placement_init`, `qa_text_overlay_intact`, plus `local_addr_stack` etc.) built at -O0 and -O1: every one prints its expected line, exit 0.
- `axtest --filter run/unsafe --filter run/ffi --filter ffi/win64_abi_oracle --filter mir/unsafe --no-cache -j 2`: TOTAL 190, PASS 188, FAIL 2, WEAK-NATIVE 0. The two failures are
  `run/unsafe/oracle_ub_compiler_sites/{broad_alloc_deref_scan,no_typed_load_of_fresh_alloc}.test` hitting the default 10 s step timeout while the machine was loaded; rerun alone (`--filter oracle_ub_compiler_sites -j 1`) all 4 PASS.
  This run includes `qa_freestanding_direct.test` and the T503 Win64 oracle.

F2 (trampoline over an existing mapping): follow-up, not cheap (needs the `VirtualAlloc` result and page state at runtime plus a panic path from LIR). F3 (cost per access): follow-up. F4: outside the paths.
The scratch tree `D:	mp_t504root` (about 170 MB, used for the experiment) could not be deleted: the safety check blocks the removal; please delete it.

STATUS: COMPLETE round=1

## Round 2 (QA F6)
Cause: the flag was only set in `driver_emit_objmodel_filtered_ex`; the `inspect --emit=lir|mi|mc` branches (HIR and `.mir`-text variants) lower to LIR without passing
there, and typeck's `thir_init` resets the interner to `fixed_unhosted = false`, so those dumps showed the hosted lowering.

Fix (`compiler/driver/pipeline.ax` only):
- new helper `pipe_sync_fixed_unhosted(ctx)`: `ctx.thir.interner.fixed_unhosted = eff_profile == FREESTANDING || KERNEL` (false for hosted, an explicit assignment);
- called right after `session_typeck_and_seed_mono` in `pipeline_stage_typeck` (the one place after the last `thir_init` that every source-input LIR producer shares);
- called in `pipeline_run_stages` after `STAGE_SOURCE` (profile final, covers the `.mir`-text inspect paths that stop at SOURCE) and after `STAGE_TYPECK`;
- `driver_emit_objmodel_filtered_ex` keeps its assignment, now through the helper.
Other LIR entry points: `compiler/backend/session.ax` `session_compile_and_emit_{lir,mi,mc,objmodel}` (backend session API used by unit/selfhost tests) take no profile and
run their own `thir_init`, so they are hosted and the default `false` is correct; `interp_opt` re-initialises its own Thir for the interpreter (no LIR); archcheck and
perf telemetry do not lower to LIR outside the driver pipeline.

What was run:
- `python tools/build_axiomc.py --out build-T504r2`: STAGE1 OK, SEED-A/STAGE2/STAGE3 (O1) OK, `FIXED-POINT (O1) OK` (sha256 8b573293a1e90bf2, seeded B==C), STAGE0-GUARD OK.
- `qa_freestanding_direct.py` with `build-T504r2/axiomc.exe`: `QA-FREESTANDING PASS`; with the round-1 compiler (`build-T504`) it fails (lir shows VirtualAlloc/KERNEL32,
  mc bytes not in the object), so the test catches F6. Extra: `--profile=freestanding|kernel --emit=lir|mi|mc -O1` on the MMIO program show no VirtualQuery/VirtualAlloc/KERNEL32
  (the lir is the direct `const 0x40001000` store); the hosted dump of the same file still has the backing.
- Hosted `inspect --emit=lir` (default and `-O1`) of all 10 `addr_native/*.ax`: byte-identical to the round-1 compiler's output (20 dumps).
- All 10 `addr_native/*.ax` built and run at -O0 and -O1: every run prints the test's expected line, exit 0.
- `axtest --compiler build-T504r2/axiomc.exe --no-cache -j 2 --filter run/unsafe --filter run/ffi --filter mir/unsafe --filter ffi/win64_abi_oracle`: `TOTAL 219 PASS 219 FAIL 0`,
  WEAK-NATIVE 0 (includes `qa_freestanding_direct.test`, all `addr_native`, `oracle_ub` and `tests/run/ffi`).
- `taskgate` not run (QA gate). The scratch patch `_workspaces/T504-round1-hosted-gate.patch` was deleted and removed from `## Files changed`.

STATUS: COMPLETE round=2
