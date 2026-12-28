---
id: T595
title: E14.6 — The own stage is exponential on nested generic instances
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T558a]
priority: 20
status: done
attempts: 1
paths: [compiler/own, compiler/own_mir_verify, compiler/mir/drop.ax, compiler/verify, compiler/driver/pipeline.ax, compiler/driver/stages/frontend.ax, tests/ui/nested_generic_time]
spec: [spec/SPEC-12-drop.md, spec/SPEC-76-performance-contract.md]
covers: []
started: 2026-12-28 06:03:32
finished: 2026-12-28 07:47:30
---
# T595 — E14.6 — The own stage is exponential on nested generic instances

## Goal
A small valid program can hang `check`. At HEAD `ca4bba63`, with `@derive(Copy) struct D<A> { l: A, r: A }`, `fn eat(b: X) {}` and
`fn f(b: X) { eat(b); eat(b); }`, `X = D<D<...i32...>>`:
| Depth | 12 | 13 | 14 | 16 |
|---|---|---|---|---|
| `check` (s, loaded machine) | 2.5 | 3.5 | 10 | 63 |

`--time-passes` at depth 13: `own` 2.27 s, of which `own_rest` 2.24 s, all other stages below 0.01 s. `own_rest` is the time `pipeline_stage_own` does not attribute to a pass.

## Scope
- Name the code behind `own_rest` and give it its own `time-own` line.
- Make each walk over the members of a type linear in the number of distinct types (cache per `TypeId`, as T558a does for `Copy`). Look for the same pattern in `needs_drop`, the
  verifiers and drop glue.

## Acceptance
- [ ] `tests/ui/nested_generic_time`, with a small `// timeout:`: depth 16 and 24 for a struct, an enum and a two-parameter struct, `check` and `build`.
- [ ] Before and after numbers for depth 12 to 24 in the report, showing linear growth.
- [ ] `FIXED-POINT (O1) OK`; `memgate` PASS.
- [ ] Full task gate passes, failing ids within `_workspaces/baseline-failures.txt`, `0 WEAK-NATIVE` for the new tests.
- [ ] Report `_workspaces/reports/T595-report.md` with exact `## Files changed`.

## Out of scope
- `typeck` and derive checks (linear since T558).

## Log
- 2026-12-22 created by architect (unblock-T558a, ADR-0067)
- 2026-12-28 06:03:32 started (attempt 1) T595-impl
- 2026-12-28 07:47:30 accepted by QA -> done
