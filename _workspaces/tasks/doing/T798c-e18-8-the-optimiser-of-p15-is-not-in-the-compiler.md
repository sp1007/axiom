---
id: T798c
title: E18.8 — The optimiser of P15 is not in the compiler: decide the pipeline of `-O2` and connect the first passes
phase: P18-compiler-architecture-2-0
owner: axiom-architect
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T798a]
priority: 17
status: doing
attempts: 1
paths: [spec/decisions, _workspaces/tasks/todo, tools/reachcheck.allow]
locks: [spec/ROADMAP.md, spec/INDEX.md, spec/SPEC-70-optir-ssa-memoryssa.md]
spec: [spec/SPEC-70-optir-ssa-memoryssa.md, spec/SPEC-25-pass-contracts-proof-carrying-ir.md, _workspaces/reports/ui-speed/README.md, _workspaces/reports/unreachable-modules/2027-01-01.txt]
covers: [REQ-OPT-292]
started: 2027-01-02 04:15:36
agent: T798c-impl
---
# T798c — E18.8 — The optimiser of P15 is not in the compiler

## Goal
`compiler/opt` has 75,600 lines. Only `mod.ax`, `const_fold.ax`, `dce.ax`, `cfg_simp.ax` and `optir` (13,200 lines) are built into `axiomc`; `inline`, `sroa`, `scalar`, `memopt`, `loops`, `loop_xform`, `bce`, `alias`, `escape`, `devirt`, `ipa`, `vectorize`, `slp`, `lto`, `pgo`, `passmgr`, `effects` and `bisect`
are not. Their tests build them as programs of their own, so gate T315 was green while `axiomc -O2` did not use them. T799r and T799t wrote a second, smaller set of passes in `mod.ax` for this reason (memory of the self-build).

## Scope
An ADR that decides, from measurements:
- One pipeline: MIR passes in `mod.ax`, or MIR to OptIR to LIR. What happens with the other set: no feature in two versions.
- For each pass: connect, later, or remove, with the gain expected on `tools/bench/vs_c` and the kernels of `_workspaces/reports/ui-speed/` and the cost in build time and memory (limits of T799v and T799w, REQ-OWNER-012). A prototype outside the tree may be used to measure.
- The order: one task for each pass or small group, each with "the pass runs in `axiomc build -O2`" shown by a remark or counter of a real build, interpreter against `-O2` fuzzing, and numbers. Inlining, splitting of structs and bounds checks are expected first, vectorising after that.
- What T315 certified and what is open now, as a correction in the change log of ROADMAP.

## Acceptance
- [ ] The ADR with the table of all passes and the numbers; the new tasks on the board (`taskctl.py lint`, `validate`, `reqcov.py --strict` and `harness_check.py` give no new problem).
- [ ] The new tasks are in `depends` of the gate T315a. T798b is changed to fit the decision.
- [ ] Report `_workspaces/reports/T798c-report.md` with exact `## Files changed`.

## Out of scope
- Code in `compiler/`. `docs/`, `bootstrap/axiom0/`.

## Log
- 2027-01-01 created by the review of the speed of drawing code
- 2027-01-02 04:15:36 started (attempt 1) T798c-impl

- 2027-01-02 architect: paths extended per QA FAIL.
