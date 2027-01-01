---
id: T826
title: E19.3 — Connect `axiomc refactor` and `axiomc query`
phase: P19-developer-tooling
owner: axiom-frontend
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T798d]
priority: 26
status: todo
attempts: 0
paths: [compiler/ai_query, compiler/driver/opts.ax, compiler/driver/pipeline.ax, compiler/driver/query_cmd, compiler/driver/refactor_cmd, compiler/obj_link_driver/mod.ax, compiler/refactor/code_actions, compiler/refactor/transforms, compiler/refactor/vcs, tools/reachcheck.allow, tests/tools/reachcheck]
spec: [_workspaces/reports/unreachable-modules/2027-01-01.txt]
---
# T826 — E19.3 — Connect `axiomc refactor` and `axiomc query`

## Goal
These modules are written and tested as separate programs, but nothing in the shipped `axiomc` reaches them by `use` from `compiler/obj_link_driver/main.ax` (T798d, `tools/reachcheck.py`). Connect them, or remove the ones an ADR decides against; do not leave a second, unused implementation beside the shipped one.

Modules owned by this task (remove each line from `tools/reachcheck.allow` in the same commit that connects or deletes it):
- `compiler/ai_query/mod.ax` (compiler.ai_query, 1409 lines)
- `compiler/driver/query_cmd/mod.ax` (compiler.driver.query_cmd, 342 lines)
- `compiler/driver/refactor_cmd/mod.ax` (compiler.driver.refactor_cmd, 378 lines)
- `compiler/refactor/code_actions/mod.ax` (compiler.refactor.code_actions, 614 lines)
- `compiler/refactor/transforms/mod.ax` (compiler.refactor.transforms, 1870 lines)
- `compiler/refactor/vcs/diff.ax` (compiler.refactor.vcs.diff, 693 lines)
- `compiler/refactor/vcs/merge.ax` (compiler.refactor.vcs.merge, 653 lines)
- `compiler/refactor/vcs/mod.ax` (compiler.refactor.vcs, 35 lines)
- `compiler/refactor/vcs/patch.ax` (compiler.refactor.vcs.patch, 767 lines)

## Scope
- Wire the modules into the real command/build path of `axiomc`. If all of it does not fit the self-build memory budget, a second executable (`axiom-tools`) is allowed only with the measured reason recorded in the report.
- Delete a module only with the decision and its test consequences recorded; a promised command is connected, not silently dropped.
- Keep `python3 tools/reachcheck.py` at exit 0 without re-adding a connected module to the allowlist.

## Acceptance
- [ ] Through the shipped program itself: the refactor and query commands perform one real operation each through the shipped program; a wrong input gives a proper error. A test that only builds a module as its own program is not evidence.
- [ ] `python3 tools/reachcheck.py` ends with 0 and no allowlist entry names a module above.
- [ ] Targeted tests plus smoke pass in the snapshot; self-build fixed point and memory are reported.
- [ ] Report `_workspaces/reports/T826-report.md` with exact `## Files changed`.

## Out of scope
- `docs/`, `bootstrap/axiom0/`. Closing a phase gate.

## Log
- 2027-01-01 created by T798d (unreachable-module list); gate T319a depends on it
