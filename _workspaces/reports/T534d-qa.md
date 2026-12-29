# T534d QA

## Round 0

Evidence measured by QA in snapshot `build-snap-T534d` (compiler `build-t534d/axiomc2`),
not taken from the report:

- Diff is exactly one annotation (`let callee: *mut HirExpr = unsafe { (*expr).callee };`
  in `pipe_naked_expr_ok`, objemit.ax:2329) plus the test pin in
  `tests/encode/naked_body/run_agree.ax.in` (annotated `*mut Node` binding dereferenced for
  the nested `v` field, checked in main, exit unchanged). Nothing outside task paths;
  `bootstrap/axiom0/` and `docs/` untouched.
- Sibling sweep of the validator (pipe_naked_report/type_ok/expr_has_let_or_for/
  block_has_let_or_for/block_ok/expr_ok/block_has_break/expr_has_break/expr_diverges/
  block_diverges): every other pointer binding is already annotated
  (`let mut arm: *mut HirMatchArm`, `let mut s: *mut HirStmt`) or a scalar field read
  (`kind`, `span`); `callee` was the only unpinned-deref binding. Report claim confirmed.
- axiom0 minimal repro with `/tmp/axiom0-triage/build/axiom0`, `--target x86_64-windows`,
  std root from the snapshot: the unannotated form ICEs with
  `internal compiler error: TypeInterner: invalid id 0` at interner.c:114 (exit 134),
  exactly the CI 318 failure; the annotated form compiles, exit 0, exe produced.
  (Full-bundle axiom0 run was impl's 5m21s evidence; QA re-ran the minimal pair only,
  per gate scope. Windows CI after push remains the final proof.)
- Taskgate in snapshot: `TASKGATE T534d exit=0` — axtest TOTAL 229 PASS 203 FAIL 0
  SKIP 26, BASELINE OK, archcheck clean (511 files, 0 violations), smoke-check OK,
  memgate PASS all 5 workloads.
- Targeted `encode/naked_body --no-cache`: TOTAL 1 PASS 1 FAIL 0. Smoke: 59/54/0/5.
- `taskctl.py changes T534d` exit 0, stages exactly the 3 reported files, no REFUSED.

## Files changed
- (none in the main tree; QA probes stayed in /tmp)

VERDICT: PASS round=0
