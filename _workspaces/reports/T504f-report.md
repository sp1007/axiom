STATUS: COMPLETE round=0

# T504f — Shared Redirect Helper for Placed-Fn Calls

## Summary
Replaced the per-call-site comparison chain in `lb_redirect_placed_callee` (`compiler/lir/builder.ax`) with a single per-module helper function `__ax_redirect_placed_callee(callee: usize) -> usize` emitted with `SYM_LOCAL` linkage:

1. `lb_redirect_placed_callee` (`compiler/lir/builder.ax`) now emits a single `LIR_INST_CALL` to `__ax_redirect_placed_callee` when `placed_count > 0` (and returns `callee_v` unchanged when `placed_count == 0`, `fixed_unhosted`, or `hir == null`).
2. `lir_build_placed_redirect_helper` (`compiler/lir/builder.ax`, re-exported via `compiler/lir/mod.ax`) constructs the `LirBody` for `__ax_redirect_placed_callee(callee: usize) -> usize` once per module when `placed_count > 0`, returning `null` when `placed_count == 0` so modules without non-literal `@addr` functions emit nothing.
3. `backend_lower_placed_redirect_helper_to_mc_checked` (`compiler/backend/session.ax`) lowers the helper through Win64 ABI, x64 isel, frame lowering, and `x64_verify_checked`, and both `session_emit_objmodel_hir` (`compiler/backend/session.ax`) and `compiler/driver/pipeline.ax` emit `__ax_redirect_placed_callee` as a module-local (`SYM_LOCAL`) symbol when `placed_count > 0`.

## Measurements (`qa_many_placed_call_sites.ax` & linear growth sweep)
Measured with `build-T504f/axiomc2.exe`:

- `tests/run/unsafe/addr_native/dynamic_fn/qa_many_placed_call_sites.ax` (64 dynamic placed functions x 64 indirect call sites):
  - Native `-O0` compile + link: **0.628 s** (`< 5 s`), `stdout`: `sum=2080 ids=64`
  - Native `-O1` compile + link: **0.510 s** (`< 5 s`), `stdout`: `sum=2080 ids=64`
- Object size & compile-time scaling (`axiomc2.exe build --emit=obj` on `N` placed functions x `N` indirect call sites):
  - `N = 16`: `0.102 s`, `39,057 bytes`
  - `N = 32`: `0.224 s`, `77,169 bytes` (`+38,112 bytes`, ~1.98x)
  - `N = 64`: `0.454 s`, `153,425 bytes` (`+76,256 bytes`, ~1.99x)
  - `N = 128`: `1.681 s`, `306,013 bytes` (`+152,588 bytes`, ~1.99x; previously 16.8 s and 1.6 MB)

Code size and compile time scale linearly (`O(placed_fns + call_sites)`).

## Verification
- **Stage-3 isolated build** (`python tools/build_axiomc.py --out build-T504f --stage 3`):
  - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == b0e30968235c9420c01780bf9d40e4d95c7d9906af3fcbcb249e29eb3e60335a` (10,146,304 bytes)
  - `STAGE0-GUARD OK`
- **Targeted suite** (`python tools/axtest.py --compiler build-T504f/axiomc2.exe --build-dir build-T504f --exclude-requires axiom0-internal -j 2 run/unsafe run/ffi link/dll link/gnu_ld_t504 conformance/p13/e13_1_unsafe_ffi_addr`):
  - `TOTAL 318 PASS 318 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`
- **Taskgate** (`python tools/taskgate.py --task T504f --compiler build-T504f/axiomc2.exe --build-dir build-T504f --exclude-requires axiom0-internal -j 2 --cache-dir "D:/projects/compiler/new lang/_workspaces/artifacts/axtest-cache" --json-out _workspaces/artifacts/taskgate-T504f-impl.json`):
  - `own`: 3/3 PASS (`WEAK-NATIVE 0`)
  - `lir`: 64/64 PASS, `mc`: 47/47 PASS, `conformance`: 28/28 PASS, `ffi`: 1/1 PASS, `run`: 194/194 PASS, `verify`: 29/29 PASS
  - `archcheck`: clean (252 files scanned, 0 violations)
  - Unrelated/contention failures in shared working tree: `link/extern_method_name_clash/bind_shutdown_vs_methods.ax` (pre-existing untracked test in working tree) and `selfhost/stage1/stage1_bootstrap.test` (step4 300s timeout under `-j 2` load; standalone Stage-3 build passed `FIXED-POINT (O1) OK`).

## Files changed
- compiler/lir/builder.ax
- compiler/lir/mod.ax
- compiler/backend/session.ax
- compiler/driver/pipeline.ax
- tests/run/unsafe/addr_native/dynamic_fn/qa_many_placed_call_sites.ax
