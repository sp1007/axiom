# T534d report — @naked validator compiles under axiom0

## Change
One-line annotation in `pipe_naked_expr_ok` (`compiler/driver/stages/objemit.ax`):
`let callee = unsafe { (*expr).callee };` becomes
`let callee: *mut HirExpr = unsafe { (*expr).callee };`.
Sibling sweep of the whole validator (pipe_naked_report/type_ok/expr_has_let_or_for/
block_has_let_or_for/block_ok/expr_ok/block_has_break/expr_has_break/expr_diverges/
block_diverges): every other pointer binding already carries an annotation
(`let mut s: *mut HirStmt`, `let mut arm: *mut HirMatchArm`) or is a scalar field read;
`callee` was the only unpinned-deref binding. No other change needed.

## Test pin
`tests/encode/naked_body/run_agree.ax.in` gains the annotated pattern: a `Node` chain,
`let inner: *mut Node = unsafe { (*e).next };` dereferenced for the nested `v` field,
checked in main (exit stays 42, count unchanged) across interp and native -O0/-O1.

## Evidence
- axiom0 (C build at /tmp/axiom0-triage/build/axiom0) compiled the complete Windows bundle
  generated from the fixed snapshot (11,568,358 bytes, `axiomc_bundle_text("x86_64-windows")`):
  `axiom0 build bundle -o axiomc1.exe --stack-reserve 67108864 --std-root <snap>/std -O1
  --target x86_64-windows` exit 0 in 5m21s, axiomc1.exe 55,429,632 bytes, 0 errors
  (108 pre-existing shadow warnings). Before the fix the same chain ICE'd with
  `TypeInterner: invalid id 0` (CI 318, reproduced in triage).
- Snapshot compiler build stage-3 seeded: FIXED-POINT (O1) OK, sha256 2057612a…
  (identical to the pre-fix compiler — the annotation changes no codegen).
- Targeted: `encode/naked_body` TOTAL 1 PASS 1 FAIL 0 (--no-cache, snapshot compiler).
  Note: the stale Dec-28 `build/axiomc2` predates T534c and fails this oracle on nb_loop;
  the snapshot-built compiler passes.
- Smoke 59/54/0/5, archcheck 511 files 0 violations.

## Files changed
- compiler/driver/stages/objemit.ax
- tests/encode/naked_body/run_agree.ax.in
- _workspaces/reports/T534d-report.md

STATUS: COMPLETE round=0
