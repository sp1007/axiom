---
id: T799u
title: E18.8 — Update two stale perf tests (`yield_now` works on Linux, `mark_copy` sub-timer)
phase: P18-compiler-architecture-2-0
owner: axiom-qa
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T651j, T595]
priority: 12
status: done
attempts: 1
paths: [tests/perf/typeck_scaling/qa_linux_first_error.py, tests/perf/own_scaling/own_wave2_subtimers_and_scaling.py, _workspaces/baseline-failures.txt]
locks: [_workspaces/baseline-failures.txt]
spec: [spec/decisions/ADR-0041-complete-suite-baseline-and-test-cache.md]
covers: [REQ-TST-046]
started: 2026-12-29 01:27:15
finished: 2026-12-29 01:45:35
---
# T799u — E18.8 — Update two stale perf tests (`yield_now` works on Linux, `mark_copy` sub-timer)

## Goal
Two tests expect behaviour that accepted tasks changed. Update the expectation and keep what each test guards.

## Scope
- `qa_linux_first_error.py`, case `repeat`: T651j implements `std.thread.yield_now` on Linux, so the build succeeds. Use
  an operation that is still refused for `x86_64-linux`, referenced through repeat arrays in two functions, so the case
  still proves one `AX_TARGET_UNSUPPORTED_OP`, at the FIRST reference and not the second. In case `tables` the text that
  must not appear is `thread` (from `yield_now`): make it name an operation that would really be refused, or the check is
  empty.
- `own_wave2_subtimers_and_scaling.py`: add `mark_copy` (T595) to `EXPECTED_OWN_SUB`; the list stays exact and ordered.
  No subset check, no change of the scaling limits.

## Acceptance
- [ ] `perf/typeck_scaling/qa_linux_first_error.test` and `perf/own_scaling/own_wave2_subtimers_and_scaling.test` pass.
- [ ] Mutation proof in the report: expecting the second place in `repeat`, and dropping one sub-timer name, each make
      the test fail.
- [ ] Both lines removed from `_workspaces/baseline-failures.txt`; report `_workspaces/reports/T799u-report.md`.

## Out of scope
- `compiler/`, `std/`. If no operation is refused on Linux any more, stop and report it.

## Log
- 2026-12-28 created by axiom-architect (full sweep 18, HEAD df6737fc; `_workspaces/reports/fullrun-18.md`)
- 2026-12-29 01:27:15 started (attempt 1) T799u-impl
- 2026-12-29 architect: both tests pass again, so their two baseline lines are removed in this task; paths extended with _workspaces/baseline-failures.txt.
- 2026-12-29 01:45:35 accepted by QA -> done
