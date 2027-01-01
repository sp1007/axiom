---
id: T798e
title: E18.8 — Connect query, incremental, parallel and artifact modules to `axiomc`
phase: P18-compiler-architecture-2-0
owner: axiom-architect
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T798d]
priority: 27
status: todo
attempts: 0
paths: [compiler/artifact/axmi, compiler/artifact/container, compiler/driver/opts.ax, compiler/driver/perf_telemetry, compiler/driver/pipeline.ax, compiler/incremental/cache, compiler/incremental/fingerprint, compiler/obj_link_driver/mod.ax, compiler/parallel/codegen, compiler/parallel/scheduler, compiler/query/db, compiler/query/engine, tools/reachcheck.allow, tests/tools/reachcheck]
spec: [_workspaces/reports/unreachable-modules/2027-01-01.txt]
---
# T798e — E18.8 — Connect query, incremental, parallel and artifact modules to `axiomc`

## Goal
These modules are written and tested as separate programs, but nothing in the shipped `axiomc` reaches them by `use` from `compiler/obj_link_driver/main.ax` (T798d, `tools/reachcheck.py`). Connect them, or remove the ones an ADR decides against; do not leave a second, unused implementation beside the shipped one.

Modules owned by this task (remove each line from `tools/reachcheck.allow` in the same commit that connects or deletes it):
- `compiler/artifact/axmi/mod.ax` (compiler.artifact.axmi, 3782 lines)
- `compiler/artifact/container/mod.ax` (compiler.artifact.container, 3795 lines)
- `compiler/driver/perf_telemetry/mod.ax` (compiler.driver.perf_telemetry, 1814 lines)
- `compiler/incremental/cache/mod.ax` (compiler.incremental.cache, 2719 lines)
- `compiler/incremental/fingerprint/mod.ax` (compiler.incremental.fingerprint, 2971 lines)
- `compiler/parallel/codegen/mod.ax` (compiler.parallel.codegen, 2208 lines)
- `compiler/parallel/scheduler/mod.ax` (compiler.parallel.scheduler, 2449 lines)
- `compiler/query/db/mod.ax` (compiler.query.db, 3508 lines)
- `compiler/query/engine/mod.ax` (compiler.query.engine, 2349 lines)

## Scope
- Wire the modules into the real command/build path of `axiomc`. If all of it does not fit the self-build memory budget, a second executable (`axiom-tools`) is allowed only with the measured reason recorded in the report.
- Delete a module only with the decision and its test consequences recorded; a promised command is connected, not silently dropped.
- Keep `python3 tools/reachcheck.py` at exit 0 without re-adding a connected module to the allowlist.

## Acceptance
- [ ] Through the shipped program itself: a second real `axiomc build` is measurably incremental (or the modules an ADR removes are gone), shown through the shipped program; a wrong input gives a proper error. A test that only builds a module as its own program is not evidence.
- [ ] `python3 tools/reachcheck.py` ends with 0 and no allowlist entry names a module above.
- [ ] Targeted tests plus smoke pass in the snapshot; self-build fixed point and memory are reported.
- [ ] Report `_workspaces/reports/T798e-report.md` with exact `## Files changed`.

## Out of scope
- `docs/`, `bootstrap/axiom0/`. Closing a phase gate.

## Log
- 2027-01-01 created by T798d (unreachable-module list); gate T318a depends on it
