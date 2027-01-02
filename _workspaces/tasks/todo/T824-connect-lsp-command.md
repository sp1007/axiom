---
id: T824
title: E19.1 — Connect `axiomc lsp` to the language-server modules
phase: P19-developer-tooling
owner: axiom-frontend
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T798d]
priority: 24
status: todo
attempts: 0
paths: [compiler/driver/lsp_cmd, compiler/driver/opts.ax, compiler/driver/pipeline.ax, compiler/lsp/handlers, compiler/lsp/protocol, compiler/lsp/vfs, compiler/obj_link_driver/mod.ax, tools/reachcheck.allow, tests/tools/reachcheck]
covers: [REQ-OWNER-017]
spec: [_workspaces/reports/unreachable-modules/2027-01-01.txt]
---
# T824 — E19.1 — Connect `axiomc lsp` to the language-server modules

## Goal
These modules are written and tested as separate programs, but nothing in the shipped `axiomc` reaches them by `use` from `compiler/obj_link_driver/main.ax` (T798d, `tools/reachcheck.py`). Connect them, or remove the ones an ADR decides against; do not leave a second, unused implementation beside the shipped one.

Modules owned by this task (remove each line from `tools/reachcheck.allow` in the same commit that connects or deletes it):
- `compiler/driver/lsp_cmd/mod.ax` (compiler.driver.lsp_cmd, 409 lines)
- `compiler/lsp/handlers/mod.ax` (compiler.lsp.handlers, 3123 lines)
- `compiler/lsp/protocol/mod.ax` (compiler.lsp.protocol, 1127 lines)
- `compiler/lsp/vfs/mod.ax` (compiler.lsp.vfs, 1337 lines)

## Scope
- Wire the modules into the real command/build path of `axiomc`. If all of it does not fit the self-build memory budget, a second executable (`axiom-tools`) is allowed only with the measured reason recorded in the report.
- Delete a module only with the decision and its test consequences recorded; a promised command is connected, not silently dropped.
- Keep `python3 tools/reachcheck.py` at exit 0 without re-adding a connected module to the allowlist.

## Acceptance
- [ ] Through the shipped program itself: `axiomc lsp` answers initialize and one document request over stdio through the shipped program; a wrong input gives a proper error. A test that only builds a module as its own program is not evidence.
- [ ] Completion after a dot (REQ-OWNER-017), through the shipped program: `_workspaces/reports/ergonomics/lsp_dot.py <axiomc>` lists `x` and `area` for `p.`, the methods of `String` for `s.`, only those that start with `pu` for `s.pu`, in the unfinished program it sends; also for `Vec<T>`, `Option<T>`, `str`, `i32`, `view<P>`. Each entry has its signature. An answer takes less than 200 ms after the first one; numbers in the report.
- [ ] `python3 tools/reachcheck.py` ends with 0 and no allowlist entry names a module above.
- [ ] Targeted tests plus smoke pass in the snapshot; self-build fixed point and memory are reported.
- [ ] Report `_workspaces/reports/T824-report.md` with exact `## Files changed`.

## Out of scope
- `docs/`, `bootstrap/axiom0/`. Closing a phase gate.

## Log
- 2027-01-01 created by T798d (unreachable-module list); gate T319a depends on it
- 2027-01-02 completion after a dot added at the request of the owner (REQ-OWNER-017)
