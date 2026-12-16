# T523 report

## Summary
Native lowering of MIR cleanup landing pads, `catch_unwind`/`resume_unwind`, `extern "C"` abort barriers and double-panic
abort for `--panic unwind` on Windows x64 (SPEC-54 AXS-PAN-010..013, REQ-FFI-094/004/019, REQ-ABI-096). The work
continues the earlier unfinished attempt (kept after review: it was correct) and adds the GNU `ld` runtime, the handler
name fix, four new native tests and the checks below.

Design (SEH-based, no hand-written helper outside the linker runtime blob):
- **LIR (`compiler/lir`)**: under `--panic unwind` every function is lowered baseline (all values live in stack slots, so no
  register is live across a landing pad). `LirInst.unwind_bb` names the cleanup block a call unwinds to; `LirBb.landing_pad`
  marks blocks entered by the unwinder; `LIR_HARDEN_UNWIND` marks the frame. An `assert` becomes
  `switch cond [0: panic_bb] otherwise ok`; the panic block calls `__ax_unwind_raise(msg)` (carrying the assert's landing pad).
  MIR cleanup chains end in `__ax_unwind_resume` (RESUME), `__ax_unwind_abort_ffi` (FFI_ABORT, `extern "C"` without adapter),
  `__ax_unwind_abort_double` (a drop that panics while unwinding), or return the `@ffi_panic_adapter` error code.
  `std.panic.catch_unwind<T>(f)` lowers to a call of `f` with a landing pad that stores `Err(payload)` via `__ax_unwind_payload`;
  `resume_unwind(e)` re-raises. Under `--panic abort` nothing of this is emitted (plain `axiom_panic` calls, no `.pdata`/`.xdata`;
  verified: the `--panic abort` image has no `.pdata`/`.xdata` sections).
- **x64 (`compiler/target/x64`)**: the semantic prologue (`x64_emit_prologue_unwind` in `frame.ax`; `encode.ax` is untouched because the
  encoder tests embed it with a minimal `coff` stub) feeds an unwind recorder
  (`UNW_OP_PUSH_NONVOL`, `SET_FPREG`, `ALLOC`, `SAVE_XMM128`), never decoding emitted bytes; `X64MI.unwind_bb` on calls and a
  zero-byte landing-pad marker (`X64_MI_ENDBR64` with `unwind_bb != 0`) give the encoder call-site scopes and pad offsets.
- **Object (`compiler/obj/coff.ax`)**: `UnwindTable` per code section; closing a function (defining its symbol) emits
  `UNWIND_INFO` + C scope table to `.xdata` and a `RUNTIME_FUNCTION` to `.pdata`, all `ADDR32NB`; the language handler is the
  plain import `__C_specific_handler`.
- **Linker (`compiler/link`)**: `.pdata` is merged, sorted by BeginAddress and published as the PE exception directory.
  `linker_emit_unwind_runtime` (only when a relocation names `__ax_unwind_*`) emits the 312-byte runtime blob
  (`raise`/`resume`/`payload`/aborts/`__ax_main_guard`, validated with `objdump -d`) with `.xdata`/`.pdata`, and points
  `axiom_start` at `__ax_main_guard` (uncaught panic -> `axiom_panic`, exit 101). `linker_rewrite_unwind_handler` binds
  `__C_specific_handler` to `ntdll$__C_specific_handler` in all four finalize paths (EXE, EXE v2, DLL, DLL v2).
- **GNU `ld` / `gcc` path (this round)**: `--rt-obj` (`pe_build_runtime_coff_obj`) now also carries the unwind runtime (code in `.text`,
  the two abort messages in `.rdata` relocated from the code, payload cells in `.data`, `.xdata`/`.pdata`), and its `axiom_start` calls
  `__ax_main_guard`. `--panic unwind` objects therefore link and behave identically with `ld`
  (`tests/link/dll/gnu_ld_run.test` cross-links every native run test, including all panic tests: 1385 tests verified).

Decisions (for the architect to turn into an ADR if wanted):
1. Unwinding uses the OS SEH machinery (`RaiseException` + `__C_specific_handler` scope tables), not a private unwinder.
   Rationale: no hand-written unwinder, deterministic, works for frames of any depth, the same tables serve GNU `ld` output.
2. `--panic unwind` functions are compiled baseline even at `-O1` (every value in a slot). Rationale: correctness of landing pads
   without a register-state model; optimisation of unwind-mode code is later work.
3. The self-linker and the runtime object share one runtime blob; for `ld` the two messages are moved to `.rdata` so no data sits in `.text`.
4. The always-present `__ax_main_guard` in `--rt-obj` changes `axiom_start` of every `ld`-linked program (semantically transparent: it only
   adds a handler scope that never fires without unwinding).

## Files changed
- compiler/link/import.ax
- compiler/link/linker.ax
- compiler/lir/builder.ax
- compiler/lir/lir.ax
- compiler/lir/mod.ax
- compiler/obj/coff.ax
- compiler/target/x64/frame.ax
- compiler/target/x64/isel.ax
- tests/run/panic_native/abort_mode_catch_ok.ax
- tests/run/panic_native/bounds_and_overflow_unwind.ax
- tests/run/panic_native/double_panic_nested_frames.ax
- tests/run/panic_native/ffi_adapter_multi_frame.ax
- tests/run/panic_native/ffi_callback_chain_abort.ax
- tests/run/panic_native/loop_panic_drops.ax
- tests/run/panic_native/nested_catch_resume.ax
- tests/run/panic_native/uncaught_root_panic.ax
- tests/run/panic_native/overaligned_frames_matrix.ax
- tests/run/panic_native/qa_deep_recursion_unwind.ax
- tests/run/panic_native/qa_field_and_generic_drops.ax
- tests/run/panic_native/qa_large_frames_unwind.ax
- tests/run/panic_native/qa_o1_unwind_parity.ax
- tests/run/panic_native/qa_overaligned_frame_unwind.ax
- tests/run/panic_oracle/catch_unwind_ok_and_err.ax
- tests/run/panic_oracle/double_panic_abort.ax
- tests/run/panic_oracle/drop_normal_exit_panic_caught.ax
- tests/run/panic_oracle/drop_reverse_order_multi_frame.ax
- tests/run/panic_oracle/ffi_boundary_abort.ax
- tests/run/panic_oracle/ffi_panic_adapter.ax
- tests/run/panic_oracle/move_and_overflow_unwind.ax
- tests/run/panic_oracle/panic_abort_no_drop.ax

## Tests
(All in `build-snap-T523`; `python tools/build_axiomc.py --out build`: `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`.)
- `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --filter run/panic_native --filter run/panic_oracle -j 2`:
  `TOTAL 48 PASS 48 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0` (the 8 `native-after: T523` directives of T522 are removed;
  `grep -rn "native-after: T523" tests` prints nothing).
- `python tests/link/dll/gnu_ld_run_oracle.py build/axiomc2.exe <tmp> .`: `GNU-LD-RUN-ORACLE ok (1385 native run tests verified)`.
- `--smoke`: `TOTAL 56 PASS 56 FAIL 0` (`WEAK-NATIVE 1` is `opt/qa_dce_run.ax [native]`, unrelated to this task).
- `python tools/archcheck.py`: `278 files scanned, 0 violations`; `harness_check.py`: `HARNESS OK`.
- Evidence: `objdump -x` of a `--panic unwind` image shows the Exception Directory `[.pdata]`, `objdump -p` shows per-function
  `UNWIND_INFO` (prologue codes, `UNW_FLAG_EHANDLER`, handler and C scope table); a `--panic abort` image has no `.pdata`/`.xdata`.
  gcc `-nostdlib -Wl,-e,axiom_start` links of `--emit=obj` unwind programs run with the same stdout and exit codes as the self-linked image.
- Affected set (`axtest.py --affected` of the changed compiler files; 391 ids): first run `TOTAL 630 PASS 609 FAIL 5 SKIP 16`. The 5 failures were
  fixed in this task: the four `tests/encode/**` tests embed `encode.ax` with a `coff` stub (so the recorder was moved out of `encode.ax` into
  `frame.ax`, `encode.ax` reverted) and `link/dll/qa_t431_tls_and_std_reachability_bounds` pins the runtime object's `.rdata` at 48 bytes (the
  abort messages moved to a `.rdata$unw` grouped section). Re-run of `encode/`, `link/dll/qa_t431`, `link/dll/gnu_ld_run`, `run/panic_native`,
  `run/panic_oracle`, `panic_hook_slot`, `gnu_ld_t504`, `e18_7`: `TOTAL 113 PASS 112 FAIL 0 SKIP 1`.
- The 8 `selfhost/**` bundle ids reported `DEFERRED` by `--affected` are left to the periodic full run (they embed `compiler.lir.lir`).

## Spec deviations
none after round 1. (Round 0 wrongly said "none": the unwind runtime printed the bare message instead of the SPEC-54 AXS-PAN-004 /
AXS-PAN-020 report `panic: <message>\n`, and over-aligned frames had no unwind info; both are fixed in round 1.)
Known limit, not a deviation: the uncaught/abort report is formatted through a 1024-byte buffer, so a panic message longer than 1000
bytes is truncated in that report (all compiler-emitted messages are far shorter). `--panic unwind` is Windows x64 only.

## Follow-ups
- `--panic unwind` + `-O1` register allocation across landing pads (currently baseline lowering): optimisation task for P13+/R7.
- SysV/ELF unwinding (`.eh_frame`) is out of scope here (Windows x64 only).

## Round 1
Fixes for `_workspaces/reports/T523-qa.md` round 0.

**F1 (stderr text).** The unwind runtime blob gets a 84-byte routine `__ax_unwind_report(ptr, len)` (GNU `as`, bytes checked with `objdump -d`) that
builds `"panic: " + message + "\n"` in the 1024-byte `__ax_unwind_fmtbuf` and calls `axiom_panic(buf, len + 8)`. The three paths that used to call
`axiom_panic` with the bare message (uncaught panic in `__ax_main_guard`, `__ax_unwind_abort_ffi`, `__ax_unwind_abort_double`) now call it. It is
present in the self-linker runtime (`linker_emit_unwind_runtime`) and in `--rt-obj` (`pe_build_runtime_coff_obj`, same relocations), so the GNU `ld` path
prints the same bytes. `uncaught_root_panic`, `ffi_callback_chain_abort`, `double_panic_nested_frames` (and the two oracle tests `double_panic_abort`,
`ffi_boundary_abort`) now check the exact `stderr:` (`panic: explicit panic\n`, `panic: panic cannot unwind across extern "C" FFI boundary\n`,
`panic: panic in a destructor during unwinding\n`) in interp, native and native-O1. The tests keep the panic reachable (`if x > 0 { panic(..) }`) so
the interp stderr is free of the unreachable-code warning.

**F2 (over-aligned frames).** Encoded, not rejected. `x64_emit_prologue_realigned` (frame.ax) now records codes the Windows x64 unwinder can follow although
`and rsp, -N` follows the pushes: listing order PUSH RBP, the callee-saved pushes, `2f - k` placeholder `PUSH_NONVOL RAX` pops (RAX is volatile, so the
junk is irrelevant), the XMM6..15 saves (offsets from `RBP - 16f`) and finally `SET_FPREG` with FrameOffset `f` = max(ceil(k/2), the depth of the
XMM slots/16), so the unwinder derives RSP := RBP - 16f and walks only RBP-relative slots. `UNWIND_INFO` now writes that FrameOffset (`UnwindTable.frame_off`).
`unwind_sec_begin_fn` is no longer skipped for realigned frames. Reasoning for the placeholders: the pushes sit at `[RBP-8k, RBP)`, the codes pop upward from
`RBP-16f`, so `16f - 8k` bytes of padding pops line the real slots up.
**Hard errors instead of silent drops** (`unwind_finish_fn`, `compiler/obj/coff.ax`): a recorded function with no ops / zero size, codes that do not fit an
`UNWIND_CODE` (offset > 255, unaligned save), a prologue > 255 bytes, > 510 bytes of codes or `FrameOffset > 15` now stop the compiler with `assert`
(the same hard-failure mechanism as `x64_verify`), and a realigned frame whose callee-saved area is deeper than 240 bytes below RBP asserts in the
prologue. No diagnostic code was registered: `compiler/diag/code.ax` belongs to T552 (decision: use the compiler `assert` until the architect assigns a code).

**Regression tests (all in `tests/run/panic_native`).** `overaligned_frames_matrix.ax` (`@align` 32/64/128 frames crossing each other, high register pressure, `f64` values
live across the panicking call, a catch, then a second catch of a single aligned frame); the QA-added `qa_overaligned_frame_unwind.ax` now passes; the four other QA tests are kept
(`qa_large_frames_unwind`, `qa_deep_recursion_unwind`, `qa_field_and_generic_drops`, `qa_o1_unwind_parity`).

Implementation note: a compiler change that caused a 4-minute-late axiom0 ICE (`TypeInterner: invalid id 0`) was `(*sec.unwind).active` on a `view<Section>` parameter in
`unwind_sec_is_active`; fixed by reading the field into a local (bootstrap stage 1 OK).

### Round 1 verification (`build-snap-T523`)
- `python tools/build_axiomc.py --out build` (snapshot refreshed on HEAD 76e63d69 + my changes): `BUILD-AXIOMC OK`.
- `axtest.py --filter run/panic_native --filter run/panic_oracle -j 2 -v`: `TOTAL 65 PASS 65 FAIL 0` (interp, native, native-O1; the exact `stderr:` checks, the QA tests
  and the new `overaligned_frames_matrix.ax` included); `WEAK-NATIVE 0`.
- `python tools/taskgate.py --task T523 --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --no-cache` (441 ids: own 22, affected 413, smoke 35):
  `TOTAL 738 PASS 721 FAIL 1 SKIP 16`. The single failure is `link/dll/gnu_ld_run.test`, and only because of **two programs outside this task**:
  `GNU-LD-RUN-ORACLE`: `2/1403 GNU ld cross-linked tests failed` = `static_items/qa_nested_atomic_drop_opt.ax` and `static_items/basic_repros_and_counters.ax`, whose *self build* (a plain
  `axiomc2 build`, no panic flag) is rejected with `AX_CTM_RESOURCE_ESCAPE` on `static IMM_GUARD: Guard = Guard { id: 77i64 };`. That diagnostic comes from the
  comptime evaluator committed by T552 (HEAD 76e63d69, after my round-0 snapshot); the two tests are not in `_workspaces/baseline-failures.txt`. It is an upstream regression
  for the coordinator/T552 to resolve (`compiler/types`, `compiler/interp*`, `compiler/diag/code.ax` are not mine). All other 1401 native run tests, including every panic test,
  cross-link with GNU `ld` and give identical exit code, stdout and stderr to the self-linked image.

STATUS: COMPLETE round=1
