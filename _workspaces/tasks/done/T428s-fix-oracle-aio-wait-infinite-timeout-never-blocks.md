---
id: T428s
title: Fix — oracle `aio_wait` with an infinite timeout (timeout_ns < 0) returns 0 at once, so reactor waits never block in interp (spurious wakeup instead of the native wait)
phase: P11-concurrency-async
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: sonnet
depends: [T428f]
priority: 35
status: done
attempts: 1
timeout_min: 240
paths: [tests/run/async/oracle_aio_wait]
locks: [compiler/interp]
spec: [spec/SPEC-35-async-io.md, spec/SPEC-34-executors-fibers.md, spec/decisions/ADR-0002-oracle-host-interface.md]
covers: [REQ-ASY-060, REQ-ORC-006]
started: 2026-12-01 00:24:09
finished: 2026-12-01 05:42:22
---
# T428s — An infinite reactor wait in the oracle waits (or reports a deadlock)

## Why
`_workspaces/reports/T428f-qa.md` "Rule 3 / oracle". `compiler/interp/oracle.ax` (~3069–3130), host intrinsic
`aio_wait(reactor, events_out, max_events, timeout_ns)`: when no completion is queued and the reactor is not `woken`, it
advances the virtual clock only for `timeout_ns > 0` and then returns 0 for every timeout, including `timeout_ns < 0`
(infinite, `turn(None)`). An infinite wait is therefore modelled as a spurious wakeup: the oracle never shows the native
"block until an event", so oracle and native diverge (T428f `qa_cross_thread_wake.ax` is fast in interp, slow natively;
the interp leg of `local_executor.ax` completes where native would wait).

## Decision (architect, 2026-11-30; TYPE B, ADR-0002 host interface semantics)
Oracle semantics of `aio_wait` when nothing is deliverable:
- `timeout_ns == 0`: non-blocking, returns 0 (unchanged).
- `timeout_ns > 0`: yields to the oracle's deterministic cooperative thread scheduler (SPEC-32 AXS-SYNC-004) while other
  oracle threads are runnable; returns as soon as a completion is queued or the reactor is woken; otherwise advances the
  virtual clock by `timeout_ns` and returns 0 (as today).
- `timeout_ns < 0` (infinite): yields to other runnable oracle threads until a completion is queued or the reactor is
  woken; pending simulated operations that can still complete (socket data, accept, file I/O) are delivered first. If no
  other oracle thread is runnable and no pending operation can ever complete, the oracle stops deterministically through
  the existing scheduler deadlock report (`sched_report_deadlock` in `compiler/interp/interp.ax`, "deadlock detected: all
  interpreter threads are blocked"), the reactor wait counting as a blocked thread — it never returns 0.
Determinism (INV-DET-003) is kept: the result depends only on the program and the scheduler's deterministic order.

## Scope
1. Implement the decision in `compiler/interp/oracle.ax` (and the scheduler hook it needs in `compiler/interp`).
2. Tests in `tests/run/async/oracle_aio_wait/` (`modes: interp native` unless a test is interp-only by nature, e.g. the
   deadlock): another thread completes the awaited operation after the wait started (interp and native agree on the
   result); a pure deadlock (`turn(None)` with nothing pending) gives the deadlock error in interp; `timeout 0` stays
   non-blocking.
3. Run `tests/std/async/**`, `tests/run/async/**`, `tests/conformance/p11/**`, `tests/ui/async/**` in interp; a test that
   only passed because of the spurious wakeup is fixed (if the test is wrong) or reported in the report (if std is
   wrong: follow-up for the architect, not fixed here).

## Acceptance
- [ ] New tests pass as specified; 20 consecutive interp runs of them give identical output.
- [ ] The listed async groups pass in all their modes; WEAK-NATIVE 0 in own tests; stage-2 fixed point holds.
- [ ] Report with an exact `## Files changed` and the list of tests whose behaviour changed.

## Out of scope
- std/async executor or timer changes (T428f owns them); native reactor behaviour.

## Notes
- Depends on T428f because T428f changes `LocalExecutor.run_until` waits and adds the cross-thread-wake test this task
  must keep green.

## Log
- 2026-11-30 created by architect (`_workspaces/reports/triage-2026-11-30-followups.md`)
- 2026-12-01 00:24:09 started (attempt 1) 
- 2026-12-01 05:42:22 accepted by QA -> done
