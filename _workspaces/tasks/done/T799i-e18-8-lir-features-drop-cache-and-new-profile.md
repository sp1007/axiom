---
id: T799i
title: E18.8 — Function lookup in LIR, clearing in the drop cache, then a new profile
phase: P18-compiler-architecture-2-0
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T799f, T799h, T558a, T651b, T651e]
priority: 10
status: done
attempts: 1
paths: [compiler/lir/builder.ax, compiler/backend/session.ax, compiler/mir/drop.ax, compiler/own/unsafe.ax, compiler/mir/lower/calls.ax]
spec: [spec/SPEC-76-performance-contract.md]
covers: [REQ-OWNER-014]
started: 2026-12-29 02:07:32
finished: 2026-12-29 03:45:12
---
# T799i — E18.8 — Function lookup in LIR, clearing in the drop cache, then a new profile

## Goal
The last two known places (about 7 s each of 111 s), and a check that nothing big is left: `lb_fn_item_target_features` (`compiler/lir/builder.ax`) walks all items for each compiled function; `drop_get_needs_cache` (`compiler/mir/drop.ax`) clears
the whole cache byte by byte whenever `expr_methods` has grown.

## Scope
- Look up functions through the symbol cache of `compiler/backend/session.ax`; clear only what was written, or use an epoch.
- `conc_find_static_item` (`compiler/own/unsafe.ax`) walks all items too: 15.9 % of the samples of a `json_fmt` compile (T799 QA, one run with 145 samples; confirm first). This one costs ordinary small programs.
- Afterwards take a new profile: the self-build at `-O0`, `-O1` and `-O2`, the scale program, a program with many generics and closures, and one with one very large function. Every function that does avoidable repeated work and has more than 3 % of
  the samples gets a draft task with its evidence.


## Acceptance
- [ ] The compiled bundle is byte-identical with the compilers before and after the change (`-O0` and `-O1`); `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`; `check` gives the same output on every file of `tests/ui`.
- [ ] CPU time of a self-build at least 10 % lower than before the task.
- [ ] CPU time of `verify_mir_own` on the bundle, clearing included, at least three times lower than at b002fc69 (carried over from T799h, which reached 2.85).
- [ ] The new profile is in the report: the ten largest functions per program, and for each whether its work is needed.
- [ ] memgate PASS; task gate passes; report `_workspaces/reports/T799i-report.md` with exact `## Files changed`.

## Notes
- Evidence: `_workspaces/reports/T799-profile.md`, sections 3 and 10. Measure with `tools/bench/compile_speed` (T799), alternating runs. Owner, 2026-12-24: find the functions that still cost much and fix them.
- Trap: casts like `address_of(x.first_field) as *Struct` break when a field is added, because the compiler sorts struct fields.

## Log
- 2026-12-24 created by orchestrator (owner request)
- 2026-12-29 02:07:32 started (attempt 1) T799i-impl
- 2026-12-29 architect: QA round 0 FAIL on the >=10% measurement only (correctness green); paths extended with compiler/mir/lower/calls.ax for draft 1 (cache mb_ga_lookup, 6.0% self) so fix round 1 can clear the bar instead of waiving it.
- 2026-12-29 03:45:12 accepted by QA -> done
