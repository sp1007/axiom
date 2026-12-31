---
id: T799y
title: E18.8 — Arena bytes differ between two equal builds; `std_index_release` fails now and then
phase: P18-compiler-architecture-2-0
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T799b]
priority: 14
status: done
attempts: 1
paths: [compiler/kernel, compiler/driver, compiler/own, compiler/diag, tests/perf/memory/std_index_release, compiler/typeck_traits/session.ax]
spec: [spec/SPEC-76-performance-contract.md]
covers: []
started: 2026-12-31 11:31:13
finished: 2026-12-31 12:04:16
---
# T799y — E18.8 — Arena bytes differ between two equal builds; `std_index_release` fails now and then

## Goal
Sweep 19 (17024594, Windows): `perf/memory/std_index_release/std_index_release.test` failed once and passed twice alone:
`peak arenas depend on root path length: short 11689291, long 11689279`.
The path is not the cause. The same command run 25 times gives different totals:
```
axiomc2 build -O1 --mem-report --std-root std -o out.exe examples/json_fmt/main.ax
```
20 runs agree and 5 differ; between two of the runs only `sess` differs, by 13 bytes, first seen at stage `own` (277156 and 277169).
The compiler of `main` before the merge (c049df06) does the same (18 of 25 agree).

## Scope
- Find what in the session arena depends on the run (a text that holds a time or an address, or an order that follows addresses). If it can reach the output, a diagnostic or an order, that is the real fault.
- Fix the cause. Do not widen the comparison of the test.

## Acceptance
- [ ] 50 runs of the command above give one single set of `mem:` arena numbers.
- [ ] `std_index_release` passes 20 times in a row.
- [ ] Report `_workspaces/reports/T799y-report.md` with the cause and exact `## Files changed`.

## Out of scope
- `docs/`, `bootstrap/axiom0/`.

## Log
- 2026-12-31 created by full run 19
- 2026-12-31 11:31:13 started (attempt 1) T799y-impl

- 2026-12-31 architect: paths extended compiler/typeck_traits/session.ax per BLOCKED round 0 (ASLR-ordered mono collection).
- 2026-12-31 12:04:16 accepted by QA -> done
