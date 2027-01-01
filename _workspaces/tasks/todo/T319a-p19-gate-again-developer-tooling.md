---
id: T319a
title: Phase P19 gate, opened again — Developer tooling in the shipped compiler
phase: P19-developer-tooling
owner: axiom-qa
reviewer: axiom-architect
model: sonnet
gate_model: opus
depends: [T319, T318a, T798d, T821, T822, T823, T824, T825, T826]
priority: 319
status: todo
attempts: 0
paths: [tests/conformance/p19, _workspaces/reports/phase-P19-review.md]
spec: [spec/ROADMAP.md, spec/SPEC-100-lsp-server-ide-engine.md, spec/SPEC-101-canonical-formatter.md, spec/SPEC-102-refactoring-engine-semantic-vcs.md, spec/SPEC-103-diagnostics-ux-ai-interface.md, spec/SPEC-104-docgen-test-framework-ux.md, _workspaces/reports/unreachable-modules/2027-01-01.txt]
---
# T319a — Phase P19 gate, opened again: Developer tooling

## Goal
T319 was accepted on tests that build the modules of the phase as programs of their own. `axiomc fmt`, `lsp`, `doc`, `test`, `refactor`, `query` and `explain` end with `unknown command`. The owner decided on 2027-01-01 to open the gate again. T319 stays in `done` as a record, because finished tasks depend on it;
the phase counts as finished only with this task.

## Scope
- The exit criteria of every epic of P19 in `spec/ROADMAP.md` §3, each shown with the `axiomc` that is shipped. A test that only builds a module by itself is no evidence here.
- T798d adds the tasks that connect the commands to `depends` of this task.

## Acceptance
- [ ] Each command of the phase is started as a user would start it, from the shipped `axiomc` (or the second executable that T798d allows), on a small project: exit code and output are compared, and a wrong input gives a proper error.
- [ ] `python tools/reachcheck.py` ends with 0, and no entry of its list belongs to a module of this phase, except what an ADR puts off or removes.
- [ ] Full suite on Windows, and green CI for Windows and Linux; `reqcov.py --strict` and `harness_check.py`.
- [ ] `phase-P19-review.md` corrected; report `_workspaces/reports/T319a-report.md` with exact `## Files changed`.

## Out of scope
- Closing by Muse: CLAUDE.md, gatekeeper rule 5. New features; faults become tasks.

## Log
- 2027-01-01 opened again by decision of the owner

- 2027-01-01 T798d added connect tasks to depends: T821, T822, T823, T824, T825, T826
