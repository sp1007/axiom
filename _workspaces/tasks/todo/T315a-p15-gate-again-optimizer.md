---
id: T315a
title: Phase P15 gate, opened again — Optimizer 2.0 in the shipped compiler
phase: P15-optimizer-2-0
owner: axiom-qa
reviewer: axiom-architect
model: sonnet
gate_model: opus
depends: [T315, T461d, T798a, T798b, T798c, T798h, T798i, T798j, T798k, T798l, T798m, T798n, T798o]
priority: 315
status: todo
attempts: 0
paths: [tests/conformance/p15, _workspaces/reports/phase-P15-review.md]
spec: [spec/ROADMAP.md, spec/SPEC-70-optir-ssa-memoryssa.md, spec/SPEC-71-alias-escape-promotion.md, spec/SPEC-72-loops-scev-bce.md, spec/SPEC-73-inlining-specialization-devirt.md, spec/SPEC-74-auto-vectorization.md, spec/SPEC-75-lto-wpo-section-gc-pgo.md, spec/SPEC-76-performance-contract.md, spec/SPEC-77-regalloc-machine-opt.md, _workspaces/reports/unreachable-modules/2027-01-01.txt]
---
# T315a — Phase P15 gate, opened again: Optimizer 2.0

## Goal
T315 was accepted on tests that build the modules of the phase as programs of their own. `axiomc -O2` does not use 62,400 of the 75,600 lines of `compiler/opt`; drawing code is 6 to 10 times slower than C. The owner decided on 2027-01-01 to open the gate again. T315 stays in `done` as a record, because finished tasks depend on it;
the phase counts as finished only with this task.

## Scope
- The exit criteria of every epic of P15 in `spec/ROADMAP.md` §3, each shown with the `axiomc` that is shipped. A test that only builds a module by itself is no evidence here.
- T798c adds the tasks that connect the passes to `depends` of this task.

## Acceptance
- [ ] For every pass that ADR of T798c keeps: a real build with `axiomc build -O2` shows by a remark or a counter that the pass ran and changed code, on a program of its conformance group.
- [ ] `python tools/reachcheck.py` ends with 0, and no entry of its list belongs to a module of this phase, except what an ADR puts off or removes.
- [ ] Full suite on Windows, and green CI for Windows and Linux; `reqcov.py --strict` and `harness_check.py`.
- [ ] `phase-P15-review.md` corrected; report `_workspaces/reports/T315a-report.md` with exact `## Files changed`.

## Out of scope
- Closing by Muse: CLAUDE.md, gatekeeper rule 5. New features; faults become tasks.

## Log
- 2027-01-01 opened again by decision of the owner
- 2027-01-02 T798c (ADR-0072): depends += T798h..T798o, the connect-or-remove tasks for every `compiler/opt` module.
