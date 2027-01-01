---
id: T821
title: E19.2 — Connect `axiomc fmt` to the formatter modules
phase: P19-developer-tooling
owner: axiom-frontend
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T798d]
priority: 21
status: todo
attempts: 0
paths: [compiler/driver/fmt_cmd, compiler/driver/opts.ax, compiler/driver/pipeline.ax, compiler/fmt/cst, compiler/fmt/printer, compiler/fmt/verify, compiler/obj_link_driver/mod.ax, tools/reachcheck.allow, tests/tools/reachcheck]
spec: [_workspaces/reports/unreachable-modules/2027-01-01.txt]
---
# T821 — E19.2 — Connect `axiomc fmt` to the formatter modules

## Goal
These modules are written and tested as separate programs, but nothing in the shipped `axiomc` reaches them by `use` from `compiler/obj_link_driver/main.ax` (T798d, `tools/reachcheck.py`). Connect them, or remove the ones an ADR decides against; do not leave a second, unused implementation beside the shipped one.

Modules owned by this task (remove each line from `tools/reachcheck.allow` in the same commit that connects or deletes it):
- `compiler/driver/fmt_cmd/mod.ax` (compiler.driver.fmt_cmd, 987 lines)
- `compiler/fmt/cst/mod.ax` (compiler.fmt.cst, 1110 lines)
- `compiler/fmt/printer/mod.ax` (compiler.fmt.printer, 3426 lines)
- `compiler/fmt/verify/mod.ax` (compiler.fmt.verify, 1795 lines)

## Scope
- Wire the modules into the real command/build path of `axiomc`. If all of it does not fit the self-build memory budget, a second executable (`axiom-tools`) is allowed only with the measured reason recorded in the report.
- Delete a module only with the decision and its test consequences recorded; a promised command is connected, not silently dropped.
- Keep `python3 tools/reachcheck.py` at exit 0 without re-adding a connected module to the allowlist.

## Acceptance
- [ ] Through the shipped program itself: `axiomc fmt` formats a real file (and `--check` refuses an unformatted one) through the shipped program; a wrong input gives a proper error. A test that only builds a module as its own program is not evidence.
- [ ] `python3 tools/reachcheck.py` ends with 0 and no allowlist entry names a module above.
- [ ] Targeted tests plus smoke pass in the snapshot; self-build fixed point and memory are reported.
- [ ] Report `_workspaces/reports/T821-report.md` with exact `## Files changed`.

## Out of scope
- `docs/`, `bootstrap/axiom0/`. Closing a phase gate.

## Log
- 2027-01-01 created by T798d (unreachable-module list); gate T319a depends on it
