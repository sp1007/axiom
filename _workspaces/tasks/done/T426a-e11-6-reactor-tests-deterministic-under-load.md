---
id: T426a
title: E11.6 test fix — make std/async/reactor iocp_completion_wakeup and qa_reactor_timer_edge_cases deterministic under load
phase: P11-concurrency-async
owner: axiom-stdlib
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T426]
priority: 150
status: done
attempts: 1
paths: [tests/std/async/reactor]
locks: []
spec: [spec/SPEC-35-async-io.md, tasks/0361]
covers: [REQ-ASY-153, REQ-ASY-158]
started: 2026-12-10 04:32:34
finished: 2026-12-10 08:01:49
---
# T426a — Reactor tests that pass only on an idle machine

## Goal
`tests/std/async/reactor/iocp_completion_wakeup.ax` and `qa_reactor_timer_edge_cases.ax` fail in all modes when the
machine is loaded (`-j 2` with other agents running) and pass alone, with both the HEAD compiler and the T514b
compiler (`_workspaces/reports/T514b-qa.md` §Pre-existing/flaky ids, §Follow-ups 2). A timing-dependent test is
broken on its own and must not be baselined as flaky. Make both deterministic without losing what they check.

## Scope
Find the real dependency first and record it in the report. Known suspects:
- Both tests use a fixed file under `build/` (`build/t426_iocp_test.bin`, `build/t426_qa_edge.bin`). The runner
  executes the modes (interp, native, native-O1) and parallel runs concurrently, so they can open, truncate and
  delete each other's file. Use a path unique per process (process id or a unique temp name from std, inside the
  test's own build dir), and remove it at the end.
- `qa_reactor_timer_edge_cases.ax` registers 10 timers against `monotonic_ns() + 500 ms` and expects them all to
  register before any fires; under the MIR interpreter on a loaded machine that lead can elapse. Replace the
  wall-clock race with a deterministic setup (register through the wheel with an explicit `now`, or use
  `advance_to` as the cancellation case already does) or with an ordering check that does not depend on elapsed
  time. Short real sleeps (`sleep_ns(500 us / 2 ms)`) may check only "fires at or after", never "before X".
- Keep every observable check of the current tests (FIFO tie-breaking, cancellation, next deadline, IOCP
  completion wake-up and data round trip); do not loosen an assertion to make it pass.
- Fix the test only. If the cause is in `std/async` or the reactor itself, stop and report it as a blocker with
  the evidence; the architect files the library fix.

## Acceptance
- [ ] Both tests pass 20 times in a row in all their modes while the machine is loaded: run them with
  `axtest.py -j 2 --no-cache` concurrently with a CPU load generator (for example 4 busy Python processes) and
  with two concurrent axtest invocations of the same ids; log the command and the counts in the report.
- [ ] The report names the root cause and shows a failing run before the fix (or explains why it could not be
  reproduced and which race the change removes).
- [ ] No regression: `tests/std/async` and the per-task gate suite pass in `build-snap-T426a`.
- [ ] Neither id is added to `_workspaces/baseline-failures.txt`.
- [ ] Report `_workspaces/reports/T426a-report.md` with exact `## Files changed`.

## Out of scope
- Library or reactor changes (blocker, see Scope).
- Other std/async flaky ids unless they share the same root cause (list them in the report).

## Notes
- Canonical syntax: `=` only, `.` paths. The std module path is `std.asyn.*` in `use` items.

## Log
- 2026-12-10 created by architect (T514b QA §Follow-ups 2)
- 2026-12-10 04:32:34 started (attempt 1) 
- 2026-12-10 08:01:49 accepted by QA -> done
