# T428f report — `Timeout` registers its deadline in the timer wheel; `LocalExecutor.run_until` gets a flag waker

## Summary
`std.asyn.timeout.Timeout` around pending I/O no longer hangs under `LocalExecutor.block_on`. Reproduced on HEAD std
(snapshot with the three HEAD files, native build of `local_executor.ax`): the program was killed by `timeout 20`
(exit 124). With the fix the new tests pass in interp, native and native-O1 with `WEAK-NATIVE 0`.

Root cause as triaged: `Timeout.poll` returned `Pending` after `wake_by_ref` on the null waker and registered no timer, so
`next_timer_delay_ns()` was `None` and `turn(None)` waited for an I/O completion that never came. A second, related
defect surfaced while fixing it: once a timer exists, `run_until` blocks in `turn(timer delay)`, and with the null waker
an I/O completion collected earlier by `try_tick()` (`poll_nonblocking`) is a lost wake, so `block_on` slept the whole
deadline (2001 ms for an `Ok` read with a 2 s deadline). Rule 2 (a real flag waker) is therefore required, not optional.

## Changes
### std/async/timeout.ax
- `Timeout<F, T>` embeds a `SleepFuture` (`timer`); on `Pending` from the inner future it polls the timer, which registers
  the deadline in the current reactor wheel (`current_timer_wheel`) with a clone of the context waker, and yields
  `Err(TimeoutError { deadline_ns })` once expired. The timer is cancelled on completion and on drop (`SleepFuture`
  `Drop`). With no wheel (no reactor) `SleepFuture` keeps the `wake_by_ref` self-wake fallback (rule 1).
  `with_deadline` builds `timer: sleep_until(deadline)`.
- `Deadline` now lives in `std/async/timer.ax` and `timeout.ax` has `pub use std.asyn.timer.Deadline` (see Decisions).
  `TimeoutError` stays here. Public paths `std.asyn.timeout.Deadline` and `std.asyn.Deadline` are unchanged.

### std/async/timer.ax
- Receives `NEVER_NS`, `Deadline` and its `impl` (moved verbatim from timeout.ax), no longer imports `std.asyn.timeout`.
- `TimerWheel.is_empty()` / `active_count()` now read `active` under the wheel lock (`tw_lock_shared`/`tw_unlock_shared`,
  the same `TimerWheel.lock` protocol as `tw_lock`) — the follow-up noted in the T428e report.

### std/async/executor.ax
- New refcounted `BlockOnWake` flag waker (`block_on_wake_*`): the caller's `Context` holds one reference, every clone
  stored in a timer or I/O slot another, so a clone outliving `run_until` stays valid.
- `LocalExecutor.run_until` (and thus `block_on`) uses it instead of the null waker: the flag is cleared before each
  poll; after a `Pending` poll the driver does `try_tick()` and, if nothing ran and the flag is not set, blocks in
  `turn(Some(next_timer_delay))` (or `REACTOR_IDLE_WAIT_NS` = 1 ms when no timer exists, because another thread cannot
  interrupt a reactor wait). A set flag (self-wake, completion collected by the tick) makes it re-poll immediately (rule 2).
- `Executor.block_on` unchanged (its wait was already capped at 1 ms by T428e and it honours timers).

## Decisions
1. Import cycle: `timeout -> timer` (for `SleepFuture`) and `timer -> timeout` (for `Deadline`) is rejected by the bundle
   generator (`std/async/structured/qa_bundle_order.test`, "imports ... not bundled before it"). Moving `Deadline` into
   `timer.ax` and re-exporting it from `timeout.ax` breaks the cycle without a new file (the task locks do not include a
   new std file). Alternative (a new `std/async/deadline.ax`) is cleaner if the architect prefers; it is a mechanical move.
2. `None` timer delay in `run_until` waits 1 ms rather than forever: wakes from other OS threads cannot reach a reactor
   wait through a plain flag; same policy as `Executor.block_on`.
3. Rule 3 (oracle): not investigated in `compiler/interp/oracle.ax` (not editable here). Observation for the architect: on
   HEAD the interp leg of `local_executor.ax` was not run, so "oracle returns immediately" is unverified by this task;
   native hangs on HEAD. The new tests agree in interp and native after the fix.

## Tests
- `tests/std/async/timeout_io_block_on/local_executor.ax` — `LocalExecutor.block_on`: no data -> `Err` after >= 20 ms;
  data first -> `Ok`, well before the 2 s deadline, timer count 0 afterwards; a pending `Timeout` polled once by hand
  registers exactly one timer and a dropped one leaves none; final `inflight=0 timers=0`.
- `tests/std/async/timeout_io_block_on/executor_block_on.ax` — the same on `Executor.new(2).block_on`.
- `tests/conformance/p11/e11_6_async_io/timeout_adapter_io.ax` — direct form of `std.asyn.timeout` `Timeout` around three
  pending reads (TCP IoBuf, TCP slice, UDP) with the buffer-safety checks of `timeout_reads_buffer_safety.ax`, plus the
  N1 file read: generous deadline -> exact bytes, already-expired deadline -> `Err`/exact `Ok`, later allocations and a
  following read intact. README untouched.

## Evidence (all in `build-snap-T428f`, build `python tools/build_axiomc.py --out build --root . --stage 2`, `_workspaces/T428f_build0.log`)
- New tests: `axtest.py --no-cache std/async/timeout_io_block_on conformance/p11/e11_6_async_io/timeout_adapter_io`:
  `TOTAL 9 PASS 9`, `WEAK-NATIVE 0` (`_workspaces/T428f_run1.log` is overwritten by the same selection; final form below).
- 10/10 repeated runs of `std/async/timeout_io_block_on` at `-j 2`, `--no-cache`: each `TOTAL 6 PASS 6`, `WEAK-NATIVE 0`
  (`_workspaces/T428f_rep10.log`).
- Suites with the final code, bundles regenerated in the snapshot:
  `axtest.py -j 2 std/async/ conformance/p11/ perf/p11_executor ui/async/ ui/concurrency/ run/async/ std/net/ std/fs/ std/io/`:
  `TOTAL 635 PASS 635 FAIL 0`, `WEAK-NATIVE 0` (`_workspaces/T428f_suites2.log`). An earlier run (`T428f_suites.log`) had
  1 FAIL (`qa_bundle_order`, the import cycle above), fixed by Decision 1.
- HEAD reproduction: native `local_executor.ax` built against the HEAD `timeout.ax`/`timer.ax`/`executor.ax` is killed
  by `timeout 20`.

## Follow-ups
- Architect: SPEC-34 AXS-EXEC-024 sentence — a deadline adapter registers its deadline with the current timer wheel
  (`SleepFuture` semantics) and `run_until`/`block_on` of `LocalExecutor` use a flag waker; a self-wake never blocks the
  driver.
- Optional: `Executor.block_on` could use the same flag waker instead of its 1 ms cap.

## Round 1 (QA findings F1, F2)

- **F1 — timer cancelled on completion.** `std/async/timer.ax`: new `SleepFuture.cancel()` (removes the registered timer
  now; the later `Drop` becomes a no-op because `registered` is cleared). `std/async/timeout.ax`: the `Ready(Ok)` arm of
  `Timeout.poll` calls `self.timer.cancel()` before returning, so a completed `Timeout` that is kept alive leaves no live
  wheel entry (expiry and immediate-ready paths were already clean).
- **F2 — cross-thread wake latency.** `std/async/executor.ax` `LocalExecutor.run_until`: the blocking reactor wait is now
  always `min(next_timer_delay, REACTOR_IDLE_WAIT_NS)` (1 ms), exactly like `Executor.block_on`; the flag waker makes the
  next iteration re-poll. This supersedes round-0 Decision 2 (1 ms cap only without timers): a wake from another OS thread
  cannot interrupt a reactor wait, so a nearer-than-deadline cap is needed whenever a timer exists too.
- **QA test adjustment.** `qa_timeout_cancels_on_completion.ax` failed only in the interp leg (`expiry_pending=0`): its
  expiry case used a 2 ms deadline, and the interpreter needed longer than that between creating the future and its first
  poll, so the first poll already saw an expired deadline. Deadline raised to 40 ms and the sleep to 80 ms (native passed
  as written); expectations unchanged. The other two QA tests are untouched.
- Evidence (`build-snap-T428f`, std-only change so the compiler build of round 0 is reused; bundles regenerated by the snapshot):
  `std/async/timeout_io_block_on` `TOTAL 15 PASS 15` (5 tests x 3 modes incl. `qa_timeout_cancels_on_completion`,
  `qa_cross_thread_wake`, `qa_deadline_reexport`), `WEAK-NATIVE 0`; 10/10 repeated runs at `-j 2` `--no-cache`
  (`_workspaces/T428f_r1_rep10.log`); wider selection `std/async/ conformance/p11/ perf/p11_executor ui/async/
  ui/concurrency/ run/async/ std/net/ std/fs/ std/io/`: `TOTAL 644 PASS 644 FAIL 0`, `WEAK-NATIVE 0`
  (`_workspaces/T428f_r1_suites.log`).

## Round 1 (QA findings F1, F2)

- **F1 - timer cancelled on completion.** `std/async/timer.ax`: new `SleepFuture.cancel()` (removes the registered timer
  now; the later `Drop` becomes a no-op because `registered` is cleared). `std/async/timeout.ax`: the `Ready(Ok)` arm of
  `Timeout.poll` calls `self.timer.cancel()` before returning, so a completed `Timeout` that is kept alive leaves no live
  wheel entry (expiry and immediate-ready paths were already clean).
- **F2 - cross-thread wake latency.** `std/async/executor.ax` `LocalExecutor.run_until`: the blocking reactor wait is now
  always `min(next_timer_delay, REACTOR_IDLE_WAIT_NS)` (1 ms), exactly like `Executor.block_on`; the flag waker makes the
  next iteration re-poll. This supersedes round-0 Decision 2 (1 ms cap only without timers): a wake from another OS thread
  cannot interrupt a reactor wait, so the cap is needed whenever a timer exists too.
- **QA test adjustment.** `qa_timeout_cancels_on_completion.ax` failed only in the interp leg (`expiry_pending=0`): its
  expiry case used a 2 ms deadline, and the interpreter needed longer than that between creating the future and its first
  poll, so the first poll already saw an expired deadline. Deadline raised to 40 ms and the sleep to 80 ms (native passed
  as written); expectations unchanged. The other two QA tests are untouched.
- Evidence (`build-snap-T428f`, std-only change so the round-0 compiler build is reused; bundles regenerated by the snapshot):
  `std/async/timeout_io_block_on` `TOTAL 15 PASS 15` (5 tests x 3 modes incl. `qa_timeout_cancels_on_completion`,
  `qa_cross_thread_wake`, `qa_deadline_reexport`), `WEAK-NATIVE 0`; 10/10 repeated runs at `-j 2` `--no-cache`
  (`_workspaces/T428f_r1_rep10.log`); wider selection `std/async/ conformance/p11/ perf/p11_executor ui/async/
  ui/concurrency/ run/async/ std/net/ std/fs/ std/io/`: `TOTAL 644 PASS 644 FAIL 0`, `WEAK-NATIVE 0`
  (`_workspaces/T428f_r1_suites.log`).

## Files changed
- std/async/timeout.ax
- std/async/timer.ax
- std/async/executor.ax
- tests/std/async/timeout_io_block_on/local_executor.ax
- tests/std/async/timeout_io_block_on/executor_block_on.ax
- tests/conformance/p11/e11_6_async_io/timeout_adapter_io.ax
- tests/std/async/timeout_io_block_on/qa_timeout_cancels_on_completion.ax
- tests/std/async/timeout_io_block_on/qa_cross_thread_wake.ax
- tests/std/async/timeout_io_block_on/qa_deadline_reexport.ax

STATUS: COMPLETE round=1
