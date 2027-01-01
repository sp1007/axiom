---
id: T823
title: E19.4 — Connect `axiomc explain` to the diagnostic modules
phase: P19-developer-tooling
owner: axiom-frontend
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T798d]
priority: 23
status: todo
attempts: 0
paths: [compiler/diag/explain, compiler/diag/ux2, compiler/driver/explain_cmd, compiler/driver/opts.ax, compiler/driver/pipeline.ax, compiler/obj_link_driver/mod.ax, tools/reachcheck.allow, tests/tools/reachcheck]
spec: [_workspaces/reports/unreachable-modules/2027-01-01.txt]
---
# T823 — E19.4 — Connect `axiomc explain` to the diagnostic modules

## Goal
These modules are written and tested as separate programs, but nothing in the shipped `axiomc` reaches them by `use` from `compiler/obj_link_driver/main.ax` (T798d, `tools/reachcheck.py`). Connect them, or remove the ones an ADR decides against; do not leave a second, unused implementation beside the shipped one.

Modules owned by this task (remove each line from `tools/reachcheck.allow` in the same commit that connects or deletes it):
- `compiler/diag/explain/mod.ax` (compiler.diag.explain, 864 lines)
- `compiler/diag/ux2/mod.ax` (compiler.diag.ux2, 1354 lines)
- `compiler/driver/explain_cmd/mod.ax` (compiler.driver.explain_cmd, 251 lines)

## Scope
- Wire the modules into the real command/build path of `axiomc`. If all of it does not fit the self-build memory budget, a second executable (`axiom-tools`) is allowed only with the measured reason recorded in the report.
- Delete a module only with the decision and its test consequences recorded; a promised command is connected, not silently dropped.
- Keep `python3 tools/reachcheck.py` at exit 0 without re-adding a connected module to the allowlist.

## Acceptance
- [ ] Through the shipped program itself: `axiomc explain <code>` prints the explanation for a real diagnostic and refuses an unknown code through the shipped program; a wrong input gives a proper error. A test that only builds a module as its own program is not evidence.
- [ ] `python3 tools/reachcheck.py` ends with 0 and no allowlist entry names a module above.
- [ ] Targeted tests plus smoke pass in the snapshot; self-build fixed point and memory are reported.
- [ ] Report `_workspaces/reports/T823-report.md` with exact `## Files changed`.

## Out of scope
- `docs/`, `bootstrap/axiom0/`. Closing a phase gate.

## Log
- 2027-01-01 created by T798d (unreachable-module list); gate T319a depends on it
