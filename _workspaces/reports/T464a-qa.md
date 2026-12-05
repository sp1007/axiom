VERDICT: PASS round=0

# T464a QA Report — SIMD `shuffle` constant array selector and folded constant lane indices (AXS-SIMD-012)

## Summary
Independent QA verification of T464a in isolated snapshot `build-snap-T464a/` (HEAD `221a6a1214bc` + 6 T464a files). All acceptance criteria, Stage-3 fixed-point build, targeted SIMD/selfhost suites, adversarial probes, live mutation spot-proof, `taskgate` (with standalone verification of the `-j 2` contention timeout on `stage1_bootstrap.test`), and repository hygiene checks PASS.

## Audit Findings
- **Diff & Spec Audit (`SPEC-42 AXS-SIMD-011/012`, `SPEC-00 §9`)**:
  - `compiler/types/typeck.ax`:
    - `tc_simd_const_int` delegates to the existing `eval_const_expr_u128` evaluator (no new evaluator). Range checks (`sel < 2 * lanes`, `idx < lanes`) apply to evaluated values, including overflow (`hi != 0` saturates to `u64::MAX`, caught by range check).
    - `tc_eval_tls_const_bytes` extended to resolve `HIR_EXPR_PATH` and `HIR_EXPR_FIELD` `HIR_ITEM_CONST` aggregates (reusing `symbol_consts` or recursing with `depth > 16` cycle guard).
    - `SIMD_SHAPE_SHUFFLE` supports inline array literals with folded constant expressions, repeat arrays `[elem; M]`, and `const` / chained `const` / associated `const` array items; caches `CONST_AGGREGATE` in `symbol_consts`; keeps `AX_SIMD_SHUFFLE_OUT_OF_RANGE` for genuinely dynamic selectors; tags the `const fn`-computed selector fallback with `BOOTSTRAP-SHORTCUT(T552)` naming open task `T552` (`_workspaces/tasks/todo/T552-e14-1-comptime-mir-eval-no-escape-const-static-init.md`).
  - `compiler/mir/builder.ax`:
    - `mb_simd_unwrap_block` and `SIMD_SHAPE_SHUFFLE` lowering read evaluated `u32` selectors from THIR (`thir_get_expr_variant` / `sym_constmap_get` `CONST_AGGREGATE`), matching `typeck`.
  - `tests/typeck/simd/const_selector/{const_array_selector,folded_expr_selector,const_selector_neg}.ax`:
    - Run tests check exact `stdout:` and carry `// native-after: T472` matching existing SIMD run tests; UI compile-fail test checks `AX_*` diagnostics.
  - Zero edits to `docs/`, `bootstrap/axiom0/`, `.claude/settings.json`, or generated bundles.

## Verification Results (all inside `build-snap-T464a/`)
1. **Stage-3 Fixed-Point Build**:
   - `python tools/build_axiomc.py --out build --stage 3`
   - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 8ed510714e03ea74aef290bcfa49a2246784f94bbadad5ca4758195d304a67a2` (10,135,040 bytes), `STAGE0-GUARD OK`.
2. **Targeted SIMD & Selfhost Suites**:
   - `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal typeck/simd mir/simd mir/simd_interp opt/simd_const selfhost/types selfhost/typeck`
   - `TOTAL 233 PASS 115 FAIL 0 SKIP 118 XFAIL 0`, `WEAK-NATIVE 0`.
3. **Adversarial Probes (ephemeral probes in `build/`, removed after run)**:
   - Positive probe (nested `const` arithmetic `[(1 + 2) * 2 - 1, K + (3 - 1), 0, (K * 2) - 4]`, associated `const` array `S.ASEL`, block-wrapped `{ SEL }`, nested `simd_extract` index `(1usize + 2usize) - 2usize`): output `60 60 10 30 | 80 10 60 30 | 30`, exit `0`.
   - Negative probe (`[-1, 0, 1, 2]`, chained OOB `const C2 = C1`, OOB repeat `[8u32; 4]`, wrong element type `const WRONG: [4]i32`, unsigned underflow `const NEG_U32: [4]u32 = [0u32 - 1u32, 0, 1, 2]`): exit `1` with expected diagnostics (`AX_TYPE_NEG_UNSIGNED`, `AX_SIMD_SHUFFLE_OUT_OF_RANGE`, `AX_TYPE_MISMATCH`).
4. **Live Mutation Spot-Proof**:
   - Mutated `tests/typeck/simd/const_selector/const_array_selector.ax` expected stdout (`10` -> `99`): `axtest.py` reported `FAIL` (`exit 1`, stdout differs at byte 9).
   - Restored byte-identically (`RESTORE_BYTE_IDENTICAL=True`): `axtest.py` reported `PASS` (`exit 0`, `WEAK-NATIVE 0`).
5. **Taskgate**:
   - `python -u tools/taskgate.py --task T464a --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --cache-dir "D:/projects/compiler/new lang/_workspaces/artifacts/axtest-cache" --json-out _workspaces/artifacts/taskgate-T464a-qa.json`
   - `own`: `3 PASS / 0 FAIL / 4 SKIP`, `WEAK-NATIVE: 0` in own/changed tests.
   - `typeck`: `35/35`, `mir`: `163/163`, `run`: `177/177`, `ui`: `52/52`, `verify`: `29/29`, `conformance`: `28/28`, `smoke`: `55/55`, `selfhost`: `107/108` (`archcheck`: `252 files scanned, 0 violations`; `smoke-check`: `OK`).
   - The single `-j 2` failure was `selfhost/stage1/stage1_bootstrap.test` timing out at 300s in step4 under `-j 2` parallel contention (pulled into the affected set by the snapshot's regenerated `tests/selfhost/generated-files.txt` header). Re-running `selfhost/stage1/stage1_bootstrap.test` standalone inside `build-snap-T464a/` passed cleanly: `TOTAL 1 PASS 1 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`.
6. **Hygiene (main repo root, read-only)**:
   - `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T464a`: 6 staged files, 0 `REFUSED`.
   - `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`.

## Files changed
Files changed: (none)
