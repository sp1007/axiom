STATUS: COMPLETE round=0

# T464a Implementation Report — SIMD `shuffle` constant array selector and folded constant lane indices (AXS-SIMD-012)

## Summary
- Updated `tc_simd_const_int` in `compiler/types/typeck.ax` to evaluate lane indices (`simd_extract`, `simd_insert`) and `simd_shuffle` selector elements through the existing `eval_const_expr_u128` constant evaluator instead of accepting only inline integer literals.
- Extended `tc_eval_tls_const_bytes` in `compiler/types/typeck.ax` to resolve `HIR_EXPR_PATH` and `HIR_EXPR_FIELD` references to `HIR_ITEM_CONST` aggregate items (reusing `symbol_consts` when present or evaluating via `evaluate_const_item` + recursive `tc_eval_tls_const_bytes`).
- Updated `SIMD_SHAPE_SHUFFLE` in `compiler/types/typeck.ax` to accept:
  - inline array literals whose elements are constant integer expressions (e.g. `[1 + 2, K, 0, 1]` with `const K`), recording each evaluated `u32` selector in THIR (`expr_variants`);
  - repeat array literals `[elem; M]` with constant element and length;
  - paths / associated constants referencing `const` `[M]u32` array items (including chained `const` arrays and `const` arrays with folded elements), range-checking every evaluated lane (`sel < 2 * lanes`) and `simd_lanes_ok(m)`, and caching the evaluated `CONST_AGGREGATE` in `(*cx.thir).symbol_consts`.
  - genuinely dynamic selectors (parameters, local `let` bindings, or dynamic elements) keep the existing `AX_SIMD_SHUFFLE_OUT_OF_RANGE` diagnostic.
- Tagged the fallback site where a `const` array item's initializer cannot be reduced by `typeck`'s constant evaluator (e.g. a `const fn`-computed selector array) with `BOOTSTRAP-SHORTCUT(T552)` (`T552`: MIR comptime evaluation during typeck).
- Updated `SIMD_SHAPE_SHUFFLE` lowering in `compiler/mir/builder.ax` (`mb_try_build_simd_call` + `mb_simd_unwrap_block`) to read the evaluated `u32` selectors from THIR (`thir_get_expr_variant` for inline/repeat arrays and `sym_constmap_get` `CONST_AGGREGATE` for `const` array items) instead of `(*e).literal.int_val`. `compiler/interp/` already consumes the lowered `MIR_RVALUE_SHUFFLE` constant operands unchanged.
- Added run and compile-fail UI tests under `tests/typeck/simd/const_selector/`.

## Files changed
- compiler/types/typeck.ax
- compiler/mir/builder.ax
- tests/typeck/simd/const_selector/const_array_selector.ax
- tests/typeck/simd/const_selector/folded_expr_selector.ax
- tests/typeck/simd/const_selector/const_selector_neg.ax

## Verification
- **Stage-3 isolated build (`build-T464a`)**: `python tools/build_axiomc.py --out build-T464a --stage 3` -> `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 8ed510714e03ea74aef290bcfa49a2246784f94bbadad5ca4758195d304a67a2` (10,135,040 bytes), `STAGE0-GUARD OK`.
- **SIMD suites**: `python tools/axtest.py --compiler build-T464a/axiomc2.exe --build-dir build-T464a --exclude-requires axiom0-internal typeck/simd mir/simd mir/simd_interp opt/simd_const` -> `TOTAL 218 PASS 100 FAIL 0 SKIP 118 XFAIL 0`, `WEAK-NATIVE 0`.
- **Taskgate**: `python tools/taskgate.py --task T464a --compiler build-T464a/axiomc2.exe --build-dir build-T464a --exclude-requires axiom0-internal -j 2 --cache-dir "D:/projects/compiler/new lang/_workspaces/artifacts/axtest-cache" --json-out _workspaces/artifacts/taskgate-T464a-impl.json`:
  - `own`: `3 PASS / 0 FAIL / 4 SKIP`, `WEAK-NATIVE: 0` in own/changed tests.
  - `typeck`: `35/35 PASS (0 failing)`; `mir`: `163/163 PASS (0 failing)`; `smoke`: `59/59 PASS (0 failing)`; `archcheck`: `252 files scanned, 0 violations`; `smoke-check`: `OK`.
  - Note: working tree had concurrent changes from sibling tasks (`T504f` etc.), which expanded the affected set to 833 tests; the only failures in that shared run were unrelated (`link/extern_method_name_clash/bind_shutdown_vs_methods.ax` from another task's dirty working tree, and timeouts on `selfhost/fixedpoint/fixedpoint.test` and `selfhost/stage1/stage1_bootstrap.test` under parallel contention — our own Stage-3 fixed-point build passed cleanly).
- **Hygiene**: `taskctl.py changes T464a` (0 `REFUSED`) and `harness_check.py` (`HARNESS OK`).
