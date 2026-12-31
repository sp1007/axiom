---
id: T599i
title: E14.6 — Compile time of an array pattern does not explode with the array length
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T558s]
priority: 16
status: done
attempts: 1
paths: [compiler/mir/drop.ax, compiler/mir/lower, compiler/own/init.ax, tests/run/array_pattern, tests/perf]
spec: [spec/SPEC-76-performance-contract.md, spec/SPEC-10-ownership.md]
covers: []
started: 2026-12-31 12:04:29
finished: 2026-12-31 13:10:42
---
# T599i — E14.6 — Compile time of an array pattern does not explode with the array length

## Goal
`fn f(a: [N]R) -> usize { let [x, ..] = a; .. }` with `R: Drop`, `build -O0` (review 2026-12-31): N = 200 0.5 s, 400 2.4 s, 800 16 s, 1600 more than 25 s, 20000 more than 50 s. Without the pattern N = 800 takes 0.6 s.
Program: `_workspaces/reports/review-muse-2026-12-31/array_pattern_800.ax`.

Read, not measured: every element becomes its own leaf with its own drop flag, and `drop_local_const_int` scans the whole body on each call.

## Scope
- Elements that a pattern does not name (`..`, `_`) stay together: a pattern with k names needs about k + 1 pieces, whatever N is.
- No quadratic scan of the body for constants.

## Acceptance
- [ ] A test in `tests/perf` holds `[x, ..]`, `[.., x]` and `[a, .., b]` on `[20000]R` under 2 s of compile time each.
- [ ] Drop counts and order for these arrays are unchanged: every element once (interp, native, native-O1), also when the move is on one path only.
- [ ] `FIXED-POINT (O1) OK`; the task gate passes, failing ids within `_workspaces/baseline-failures.txt`, `0 WEAK-NATIVE` for the new tests.
- [ ] Report `_workspaces/reports/T599i-report.md` with exact `## Files changed`.

## Out of scope
- `docs/`, `bootstrap/axiom0/`.

## Log
- 2026-12-31 created by the review of branch `muse` (`_workspaces/reports/review-muse-2026-12-31.md`)
- 2026-12-31 12:04:29 started (attempt 1) T599i-impl
- 2026-12-31 13:10:42 accepted by QA -> done
