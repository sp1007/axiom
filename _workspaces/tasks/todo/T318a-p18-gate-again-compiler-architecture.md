---
id: T318a
title: Phase P18 gate, opened again — Compiler architecture 2.0 in the shipped compiler
phase: P18-compiler-architecture-2-0
owner: axiom-qa
reviewer: axiom-architect
model: sonnet
gate_model: opus
depends: [T318, T798d, T798e, T798f, T699l, T798g]
priority: 318
status: todo
attempts: 0
paths: [tests/conformance/p18, _workspaces/reports/phase-P18-review.md]
spec: [spec/ROADMAP.md, spec/SPEC-21-query-engine-semantic-db.md, spec/SPEC-22-incremental-compilation.md, spec/SPEC-23-parallel-compilation.md, spec/SPEC-24-artifact-format-module-interfaces.md, spec/SPEC-25-pass-contracts-proof-carrying-ir.md, spec/SPEC-26-windows-artifact-kinds.md, spec/SPEC-27-separate-compilation-linker-v2.md, _workspaces/reports/unreachable-modules/2027-01-01.txt]
---
# T318a — Phase P18 gate, opened again: Compiler architecture 2.0

## Goal
T318 was accepted on tests that build the modules of the phase as programs of their own. 29,700 lines of this phase (query database, incremental and parallel compilation, artifacts, pass contracts, section GC and ICF) are not in `axiomc`. The owner decided on 2027-01-01 to open the gate again. T318 stays in `done` as a record, because finished tasks depend on it;
the phase counts as finished only with this task.

## Scope
- The exit criteria of every epic of P18 in `spec/ROADMAP.md` §3, each shown with the `axiomc` that is shipped. A test that only builds a module by itself is no evidence here.
- T798d adds the tasks that connect the modules to `depends` of this task.

## Acceptance
- [ ] For each epic E18.1 to E18.7: a command of `axiomc` that uses it, with a result that differs when the feature is off (time of a second build, section size, certificate), on the shipped program.
- [ ] `python tools/reachcheck.py` ends with 0, and no entry of its list belongs to a module of this phase, except what an ADR puts off or removes.
- [ ] Full suite on Windows, and green CI for Windows and Linux; `reqcov.py --strict` and `harness_check.py`.
- [ ] `phase-P18-review.md` corrected; report `_workspaces/reports/T318a-report.md` with exact `## Files changed`.

## Out of scope
- Closing by Muse: CLAUDE.md, gatekeeper rule 5. New features; faults become tasks.

## Log
- 2027-01-01 opened again by decision of the owner

- 2027-01-01 T798d added connect tasks to depends: T798e, T798f, T699l, T798g
