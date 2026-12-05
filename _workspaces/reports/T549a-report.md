# T549a — Implementation Report

STATUS: COMPLETE round=0

## Summary

Fixed the non-deterministic `0xC0000005` (`3221225477`, `STATUS_ACCESS_VIOLATION`) crash in `axiomc.exe build -O1` when compiling `tests/conformance/p11/e11_5_executors/fiber_switch_conformance.ax`.

## Root Cause Analysis

1. **Reproduction & Fault Isolation:**
   - Repeated `build -O1` invocations reproduced `0xC0000005` (`3221225477`) in `axiomc2.exe`.
   - Windows Application Event Log captured the exact faulting RVA (`0x00510f0b`), which disassembled to `mov (%rax), %ecx` inside `check_callable_bound_outputs_for_call` (`compiler/types/typeck.ax`), immediately after `ptr_add<u32>(args, i)` when reading `*typeid_at((*substs).args, base_offset + m_idx)`.

2. **Use-After-Free in `compiler/types/typeck.ax`:**
   - `ptr_substmap_get(view((*cx.thir).expr_substs), key)` (`compiler/types/types.ax:2055`) returns a raw `*mut GenericArgsSlice` pointing directly into the hash table's heap-allocated `m.vals` array.
   - Whenever `ptr_substmap_insert` triggers `ptr_substmap_grow` (`compiler/types/types.ax:1971`), `m.vals` is reallocated and `old_vals` is freed via `heap_free`.
   - In both `check_expr_call` (`compiler/types/typeck.ax:9060`) and `check_expr_method_call` (`compiler/types/typeck.ax:11288`), the raw `*mut GenericArgsSlice` returned by `ptr_substmap_get` (`call_substs` and `method_substs` / `bound_substs`) was cached **before** the argument type-checking loop (`while ((a as usize) != 0)`) and then dereferenced **inside and after** the loop (`tc_build_callable_hint_ty`, `check_future_bound_outputs_for_call`, `check_callable_bound_outputs_for_call`, `tc_check_generic_trait_bounds_for_call`, and `method_substs` variable resolution).
   - In `fiber_switch_conformance.ax`, generic calls/methods with `F: FnOnce<R>` callable bounds (such as `Fiber.new(|| -> i64 { ... })` and `FiberBuilder.new().spawn<F, Y, R>(f)`) pass closure arguments whose bodies contain nested generic calls. Type-checking those closures calls `ptr_substmap_insert` on `(*cx.thir).expr_substs`, growing the table and freeing `old_vals` while `call_substs` / `method_substs` / `bound_substs` still pointed into it.
   - Because Windows `HeapFree` does not deterministically overwrite or unmap freed blocks on every run (LFH / ASLR / heap layout dependent), the dangling read either silently succeeded or read corrupted `args`/`count` fields and crashed with `0xC0000005`.

3. **Fix:**
   - In both `check_expr_call` and `check_expr_method_call` in `compiler/types/typeck.ax`, immediately copy the `GenericArgsSlice` (`{ args, count }`) by value into a stack local (`call_substs_copy` / `method_substs_copy`) right after `ptr_substmap_get`, and pass `address_of(...)` (`*const GenericArgsSlice`) to the argument loop and post-loop bound-checking / deep-resolve code. The underlying `args: *mut TypeId` array is arena-allocated in `(*cx.thir).interner.arena` and never moves or frees during type-checking.
   - Audited all other `*_map_get` call sites in `compiler/types/typeck.ax`; all other call sites consume the returned value immediately without holding the pointer across map growth.

## Files changed

- `compiler/types/typeck.ax` (+34/-6 lines)

## Verification

1. **Stage-2 == Stage-3 Fixed Point (`python tools/build_axiomc.py --out build --stage 3`):**
   - `STAGE1 OK: build/axiomc1.exe (37526528 bytes, sha256=3184f9171bcc1a20)`
   - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 2ee8969f0934e0da0c0c343d816fdc16ddc26c13df8a9633769600663661eb9b (10105344 bytes)`
   - `STAGE0-GUARD OK: axiomc1 and B produced byte-identical .exe on 6 smoke program(s)`
   - `BUILD-AXIOMC OK: build/axiomc2.exe`

2. **20x consecutive `-O1` builds + execution on `fiber_switch_conformance.ax`:**
   - `20/20 -O1 builds OK; run rc=0 stdout=OK fiber_switch_conformance 1 101204306102205103 40 1020301121311222`

3. **`axtest` on `conformance/p11/e11_5_executors/fiber_switch_conformance.ax`:**
   - `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal conformance/p11/e11_5_executors/fiber_switch_conformance.ax`
   - `TOTAL 3 PASS 3 FAIL 0 SKIP 0 XFAIL 0` (`[interp]`, `[native]`, `[native-O1]`), `WEAK-NATIVE 0`

4. **`taskgate.py --task T549a` (`_workspaces/artifacts/taskgate-T549a-impl.json`):**
   - `own`: `1/1` (`3/3` PASS)
   - `typeck`: `32/32` PASS (`0` failures)
   - `smoke`: `34/34` (`57/57` PASS, `0` failures)
   - `archcheck`: `252 files scanned, 0 violations`
   - `smoke-check`: `OK`
   - `WEAK-NATIVE`: `0 in own/changed`
   - Note: `taskgate` exited 1 solely due to (a) 15 `selfhost/*/bundles_current.test` (and `qa_t441`, `qa_t442`) reporting stale generated bundles in `tests/selfhost/` after editing `compiler/types/typeck.ax` (per rules, generated bundles in `tests/selfhost/generated-files.txt` are not edited by impl and are regenerated via `tools/bundles.py --all` at merge/rebase), and (b) 1 pre-existing untracked test `link/extern_method_name_clash/bind_shutdown_vs_methods.ax` from another task in the shared working tree.

5. **`harness_check.py`:**
   - `python .claude/skills/axiom-tasks/scripts/harness_check.py` -> `HARNESS OK`
