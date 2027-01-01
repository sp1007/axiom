---
id: T798d
title: E18.8 — Every compiler module is in `axiomc` or on a list with a task: 154,000 of 450,000 lines are not
phase: P18-compiler-architecture-2-0
owner: axiom-architect
reviewer: axiom-qa
model: opus
gate_model: opus
depends: []
priority: 10
status: done
attempts: 1
paths: [tools/reachcheck.py, tools/reachcheck.allow, tests/tools/reachcheck, _workspaces/tasks/todo]
locks: [spec/ROADMAP.md, .github/workflows/ci.yml]
spec: [spec/SPEC-20-selfhost.md, _workspaces/reports/unreachable-modules/2027-01-01.txt]
covers: [REQ-OPT-292]
started: 2027-01-01 16:23:16
finished: 2027-01-01 18:10:08
---
# T798d — E18.8 — Every compiler module is in `axiomc` or on a list with a task

## Goal
Tasks were accepted because their modules pass tests as separate programs, although nothing in `axiomc` calls them. `axiomc fmt`, `lsp`, `doc`, `test`, `pkg`, `abi`, `sdk`, `trust`, `workspace`, `refactor` and `explain` all end with `unknown command` (tried 2027-01-01), and the program still calls itself `axiom0` there.
The gates of P15, P18 and P19 are closed. Measured with `measure.py` beside the list: the module list of the build, and the functions in the built source. By the phase of the task that added the file: P15 66,200 lines, P18 29,700, P19 27,800, P20 22,300, P16 7,200 (back ends in work), others 1,000. All those tasks are `done`.

## Scope
- `tools/reachcheck.py`: from `compiler/main.ax` (or the root of the build) follow `use` to all modules, and compare with the files under `compiler/`. A module that is not reached must stand in `tools/reachcheck.allow` with a task id that is not `done`. Anything else is an error. In CI and in the task gate.
  It says "reached by `use`"; a second list names public entry points that nobody calls, as information.
- Go through the modules that are not reached: back ends in work (AArch64, RISC-V, WebAssembly) keep their tasks; for the rest decide connect, later, or remove. Commands that are promised and written (`fmt`, `lsp`, `test`, `doc`, `pkg`, `explain`) get a task each that ends with the command working in the real `axiomc`,
  tested through that program. If all of it does not fit into the memory of the self-build, a second executable (`axiom-tools`) is allowed; say why.
- The rule for later: the acceptance of a task that adds a module to `compiler/` is shown through `axiomc` itself, or the module goes on the list with the task that connects it. Put the sentence into `.claude/agents/axiom-qa.md` and the template of `axiom-tasks` through the orchestrator (propose the text in the report).
- A correction in the change log of ROADMAP: which exit criteria of P15, P18 and P19 are not met by the shipped program.

## Acceptance
- [ ] `python tools/reachcheck.py` ends with 0 on the tree; a test adds an unused module and a list entry with a finished task, and both are errors.
- [ ] Every entry of the list has an open task; the new tasks pass `taskctl.py lint` and `validate`.
- [ ] Report `_workspaces/reports/T798d-report.md` with the table of all modules not reached and the decision for each, and exact `## Files changed`.

## Out of scope
- Connecting the modules (the new tasks), the optimiser (T798c). `docs/`, `bootstrap/axiom0/`.

## Notes
- The owner wants this before new features (2027-01-01). Order for the tasks that connect: `fmt`, `test`, `explain`; then the passes (T798c); then `lsp`, `doc`; then incremental builds and `pkg`.
- Every new task goes into `depends` of its gate: T318a (P18), T319a (P19), T320 (P20).

## Log
- 2027-01-01 created by the review of the speed of drawing code
- 2027-01-01 priority 15 -> 10 by decision of the owner
- 2027-01-01 16:23:16 started (attempt 1) T798d-impl
- 2027-01-01 18:10:08 accepted by QA -> done
