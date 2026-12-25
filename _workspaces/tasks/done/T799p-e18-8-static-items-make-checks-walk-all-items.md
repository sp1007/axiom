---
id: T799p
title: E18.8 — One `static` item makes the ownership checks walk all items for every path
phase: P18-compiler-architecture-2-0
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T799n]
priority: 10
status: done
attempts: 1
paths: [compiler/own/unsafe.ax, tests/perf/typeck_scaling]
spec: [spec/SPEC-76-performance-contract.md]
covers: [REQ-OWNER-012]
started: 2026-12-26 03:46:09
finished: 2026-12-26 05:09:34
---
# T799p — E18.8 — One `static` item makes the ownership checks walk all items for every path

## Goal
Compile time does not depend on whether a program has a `static`. `conc_find_static_item` (`compiler/own/unsafe.ax`) returns at once when the program has no static item (`static_count == 0`); with one or more it walks all items of the program for
every path that is looked up. `gen_find_static_item` in the same file always walks. Found by T799l on 2026-12-25: `_workspaces/artifacts/T799l/static_mut_endless.ax` (4000 small functions, one unused `static`) needs 22-25 s to check, 4 s without that line,
and the time grows with the square of the number of functions.
Consequence: the bundle of the compiler for Linux has 10 statics (heap of `std.sys.linux`), the one for Windows none. The cross build for Linux takes 890-1175 s, the Windows build about 110 s. T651p puts statics into the Windows std: accept it only after
this task, or each bootstrap and the CI become as slow.

## Scope
- Look at the static items only (a list or an index by symbol and by name built once), with the same answer as the walk: the first match in item order, symbol before name as today.
- Then measure the Linux cross build again and look for further walks over all items that start with a static item (profile; other files are a finding for the board, not part of this task).
- The new code is compiled by the frozen axiom0: annotate locals taken from a field that points to its own struct (see `impl_list_push` in `compiler/traits/solver.ax`).

## Acceptance
- [ ] The time to check the T799l program with the `static` is within 15 % of the time without it; a scaling test in `tests/perf/typeck_scaling` compares 1000 and 4000 functions with a static and fails on today's compiler.
- [ ] Same diagnostics and same MIR as before on all `tests/ui` and `tests/run` programs with a static item.
- [ ] Time of the Linux cross build before and after in the report.
- [ ] `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`, and one build with `--force` and an empty `--cache-dir`; the task gate passes; report `_workspaces/reports/T799p-report.md` with exact `## Files changed`.

## Out of scope
- `docs/`, `bootstrap/axiom0/`, other quadratic lookups (T799f).

## Log
- 2026-12-25 created by the orchestrator (finding of T799l and T651f, checked in the source and in both bundles)
- 2026-12-26 orchestrator: T799p goes first; T558i (blocked after its third check, change set parked) rebases on it
- 2026-12-26 03:46:09 started (attempt 1) T799p-impl
- 2026-12-26 05:09:34 accepted by QA -> done
