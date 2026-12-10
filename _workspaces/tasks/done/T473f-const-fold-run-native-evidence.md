---
id: T473f
title: Test fix — opt/const_fold_run.ax checks an exact non-zero exit code (WEAK-NATIVE), with the selfhost fixtures that embed it updated
phase: P12-numeric-floating-point-simd
owner: axiom-qa
reviewer: axiom-architect
model: sonnet
gate_model: sonnet
depends: []
priority: 121
status: done
attempts: 1
paths: [tests/opt/const_fold_run.ax, tests/selfhost/opt/gen_opt_tests.py, tests/selfhost/opt/harness_opt_pipeline.ax.in, tests/selfhost/opt/harness_opt_unit.ax.in, tests/selfhost/interp_opt/gen_interp_opt_tests.py, tests/selfhost/driver/gen_driver_tests.py, tests/selfhost/backend/gen_backend_tests.py, tests/selfhost/goldens]
locks: []
spec: [spec/ROADMAP.md, tasks/0361]
covers: [REQ-TST-072]
started: 2026-12-10 15:35:27
finished: 2026-12-10 20:43:30
---
# T473f — Native evidence for `opt/const_fold_run.ax`

## Goal
`tests/opt/const_fold_run.ax` returns 0 on success and has no `exit:`/`stdout:` expectation, so its native runs
are WEAK-NATIVE: exit 0 is not evidence (standing QA rule after T134). Make it check an exact non-zero exit code
while it keeps testing constant folding at `-O1` (T473d QA §Follow-ups 3).

## Scope
- Change the program so that the folded branch returns a distinctive non-zero value and the other branch returns
  a different one, for example `if a + b == 42 { return 42 } return 1`, and add `// exit: 42`. Keep the shape
  (two `let`s, one comparison, one branch) so that it is still a constant-folding fixture.
- The file is embedded by selfhost generators and fixtures. Update every expectation that depends on its text, MIR
  or exit code:
  - `tests/selfhost/opt/gen_opt_tests.py`: Case 7 input/expected MIR, entries 13 and 14, and
    `load_opt_fixture_as_fn`.
  - The `tests/selfhost/opt/*.ax.in` templates.
  - `tests/selfhost/interp_opt/gen_interp_opt_tests.py`: the `run_b` entry and its expected exit 0.
  - `tests/selfhost/driver/gen_driver_tests.py` and `tests/selfhost/backend/gen_backend_tests.py`.
  - `tests/selfhost/goldens/` where a golden is derived from it.
  Regenerate through `tools/gen_selfhost_bundles.py`. Generated bundles are build products and are never committed
  or listed (ADR-0054 D2).
- If a consumer pins exit 0 in a place outside `paths:` (for example the `tools/bootstrap.py` stage-0 smoke set),
  stop and report it rather than editing it.

## Acceptance
- [ ] `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --no-cache -v opt/const_fold_run`:
  interp, native and native-O1 PASS with `exit: 42`, WEAK-NATIVE 0.
- [ ] A mutation check: changing the expectation to `exit: 43` makes all three modes FAIL (revert afterwards).
- [ ] `python tools/gen_selfhost_bundles.py --check` (or the generators' `--check`) is clean, and the selfhost
  groups `opt`, `interp_opt`, `driver` and `backend` pass, together with `tests/opt` and the smoke pool `opt`.
- [ ] Report `_workspaces/reports/T473f-report.md` with an exact `## Files changed`.

## Out of scope
- Other WEAK-NATIVE tests. `fuzz/qa_seed_test.ax` was fixed directly by the architect on 2026-12-10, and the
  `run/closure` ones are pre-existing.

## Notes
- Source: `_workspaces/reports/T473d-qa.md` §Follow-ups 3.

## Log
- 2026-12-10 created by architect (triage of T473d QA follow-ups)
- 2026-12-10 15:35:27 started (attempt 1) 
- 2026-12-10 20:43:30 accepted by QA -> done
