---
id: T799v
title: E18.8 — `-O1` build time ratio of 600 to 150 units is above 5: find the non-linear part
phase: P18-compiler-architecture-2-0
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T486]
priority: 14
status: done
attempts: 1
paths: [compiler/target/x64, compiler/mir, compiler/lir, compiler/opt, compiler/link, compiler/obj, compiler/backend, compiler/driver, tests/perf/build_scaling]
locks: [_workspaces/baseline-failures.txt]
spec: [spec/decisions/ADR-0041-complete-suite-baseline-and-test-cache.md]
covers: [REQ-OPT-292]
started: 2027-01-02 03:39:20
finished: 2027-01-02 07:59:37
---
# T799v — E18.8 — `-O1` build time ratio of 600 to 150 units is above 5: find the non-linear part

## Goal
`perf/build_scaling/build_scaling_o1.test` fails reproducibly (quiet machine, 3 rounds): ratio 5.08-5.12, limit 5.00
(150 units 0.330 s, 600 units 1.69 s). The a64bc7c4 compiler gives 4.75-4.78 (0.55 s, 2.64 s), so HEAD is faster in
absolute time; the small size probably gained more than the large one. Find out before changing anything.

The `-O0` sibling `perf/build_scaling/build_scaling.test` (build(600)/build(150) <= 5, not in the baseline) has little margin too: it passed 3 of 3 runs
alone and failed once in a loaded sweep (T588-report.md, round 2). Four alternating runs gave ratios 4.54, 4.51, 4.65, 3.32 with T588 and 4.50, 4.55, 4.29,
4.59 without, so no change of T588 is the cause.

## Scope
- Include the `-O0` build in the measurement table and say what gives it its margin.
- Measure first: `build --time-passes` at 150, 600 and 1200 units, `-O1`, every pass and `time-build:` sub-timer, HEAD
  against a64bc7c4. The report has the table and names each pass whose time grows more than 4x for 4x input, or shows
  that none does (the ratio then comes from a fixed cost that shrank).
- A super-linear pass is fixed.
- The limit is not simply raised. A change of the test (size, metric) is allowed only when the table proves that no pass
  is super-linear, and the new form must still fail on the quadratic behaviour T486 removed (show it with a mutation or
  an old compiler).

## Acceptance
- [ ] Measurement table in `_workspaces/reports/T799v-report.md`.
- [ ] `build_scaling.test` also passes in 3 runs on a loaded machine (full suite or `-j 4` beside a build).
- [ ] `build_scaling_o1.test` and `build_scaling.test` pass in 3 solo runs; the O1 line is removed from
      `_workspaces/baseline-failures.txt`.
- [ ] The `-O1` build at 600 units is not slower than at HEAD; `FIXED-POINT (O1) OK`; the task gate passes.

## Out of scope
- General speed work (T799b, T799f, T799i). `docs/`, `bootstrap/axiom0/`.

## Log
- 2026-12-28 created by axiom-architect (full sweep 18, HEAD df6737fc; `_workspaces/reports/fullrun-18.md`)
- 2026-12-28 architect: scope += `build_scaling.test` (-O0), which failed once under load (T588-report.md)
- 2027-01-02 03:39:20 started (attempt 1) T799v-impl
- 2027-01-02 07:59:37 accepted by QA -> done
