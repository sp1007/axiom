# T428e report — multi-worker Executor + reactor: counter race and I/O starvation

## Summary
Both defects are fixed in `std/async/reactor.ax` and `std/async/executor.ax`; three regression tests plus the E11.6
`taskgroup_async_io` direct form pass in interp, native and native-O1 (`WEAK-NATIVE 0`). Reproduced on the HEAD std
(scratch copy of the snapshot with the two HEAD files): all three new tests fail in interp with
`AX_UNSAFE_INTERP_UB unsynchronized data race` at `reactor.ax:239` (`in_flight_count`), and `yield_spin_udp` hangs in
native (killed after 20 s).

Two further defects of the same integration surfaced while stress-testing two workers; both are fixed in the same two
files because the acceptance ("10/10 repeated runs") cannot hold without them:

1. **Lost completion (submit/register race).** `aio_submit_*` hands the operation to the OS before `register_op` records
   the slot. With two threads turning the reactor, another thread's `turn` can take the completion event first, find no
   slot and drop it, so the awaiting task hangs forever. On HEAD the 2-worker TCP echo test hung in about 10% of native
   runs under load (6 of 60), my first version about 2% (2 of ~140), 0 of 125 after the fix. Fix: `turn` keeps an event
   whose op id is unknown in a bounded orphan table (`OrphanEvent`, 256 entries, oldest dropped) and `register_op`
   claims it, creating the slot already `Completed` (no `in_flight_count` increment).
2. **LIFO starvation of the local deque.** A task that re-queues itself (`yield_now` loop) is popped again by the owner
   forever, so a task woken earlier by the reactor and sitting deeper in the same local deque never ran
   (`in_flight_count` was already 0 but the receiver was never polled). Fix: the existing every-61-polls fairness tick,
   when the global queue is empty, takes the oldest task of the worker's own deque (`worker_steal_from(w)`, FIFO end).

## Changes
### std/async/reactor.ax
- F4 / rule 1: `in_flight_count()`, `zombie_count()`, `reclaimed_zombie_count()` read under `Reactor.lock`
  (`reactor_lock`/`reactor_unlock` now take `view<Reactor>`; `Atomic` methods take `view`). `has_pending_work()` takes
  the counter via `in_flight_count()` and reads `TimerWheel.active` under the wheel's own lock (private
  `timer_wheel_lock/unlock` here use the same `TimerWheel.lock` protocol as `tw_lock`; `timer.ax` is not in this task's
  locks, see Follow-ups). `shutdown` reads the counter through the locked accessor. No other reactor field is read
  across threads without the lock (`is_closed`/`os_handle` are written only in `shutdown` after the workers joined).
- Orphan-event table described above (`OrphanEvent`, `claim_orphan`, `push_orphan`, freed in `shutdown`).

### std/async/executor.ax
- F6 / rule 2: `REACTOR_TURN_INTERVAL = 32`. A worker (and a `block_on` caller) that has polled 32 tasks in a row without
  turning the reactor makes a non-blocking turn (`turn(Some(0))`, only when `has_pending_work()`) before the next task.
  Counter `polls_since_turn` is reset by every turn and by the idle path.
- At most one thread at a time waits in a blocking (non-zero timeout) turn: `ExecutorInner.reactor_turn_owner`
  (`Atomic<u32>`, `blocking_turn_enter/leave`); an idle worker that does not get it yields instead of waiting too.
- `Executor.block_on`: same fairness counter, takes the same turn ownership, and its blocking wait is capped at
  `REACTOR_IDLE_WAIT_NS` (1 ms) because its own waker is null (the awaited future may be completed by a worker, not by
  the reactor; previously `turn(None)` could block indefinitely).
- LIFO-starvation fix in the worker loop (point 2 above).

**One sentence for SPEC-34 (architect):** a worker that has polled `REACTOR_TURN_INTERVAL` (32) tasks in a row without
turning the reactor performs a non-blocking `turn(Some(0))` before the next task, at most one thread waits in a
blocking reactor turn at a time, and every 61st poll a worker takes the global queue and then the oldest task of its own
deque, so neither I/O completions nor reactor-woken tasks can be starved by tasks that keep re-queueing themselves.

### Tests
- `tests/std/async/executor_reactor_mt/tcp_echo_poll.ax` — `Executor.new(2)`, two TCP echo server/client pairs
  (4 tasks) while `main` polls `in_flight_count`/`zombie_count`/`has_pending_work`; the client retries `connect`
  (oracle listener has no backlog, F2, and with two workers the first-poll order is not fixed).
- `tests/std/async/executor_reactor_mt/yield_spin_udp.ax` — two workers, two `yield_now` spinners (every worker always
  has a runnable task) plus a UDP receiver and sender; completes only when the reactor is turned while tasks are
  runnable and the woken receiver is not starved. `main` never touches the reactor.
- `tests/std/async/executor_reactor_mt/timers_io_poll.ax` — timers (`sleep_ms` 15/25 ms, sender delayed 40 ms) + UDP
  I/O on two workers while `main` polls `has_pending_work()` (timer-wheel half of F4); lower-bound checks on the wake
  times only (no order assertions).
- `tests/conformance/p11/e11_6_async_io/taskgroup_async_io.ax` — now `Executor.new(2)`, `main` observes the reactor
  (`try_next` poll loop) while the group runs; the client retries `connect`; `stdout:` unchanged. README untouched.

## Evidence (all in `build-snap-T428e`)
- Build: `python tools/build_axiomc.py --out build --root . --stage 2` -> `BUILD-AXIOMC OK`
  (`_workspaces/T428e_build.log`).
- New tests + taskgroup test: 12/12 PASS in interp, native, native-O1, `WEAK-NATIVE 0`
  (`_workspaces/T428e_run1.log`, before the two extra fixes: 9/9 + taskgroup).
- Repetition with the final code: `axtest.py --no-cache -j 2 std/async/executor_reactor_mt` x10
  (`_workspaces/T428e_rep10b.log`): 10/10 runs `TOTAL 9 PASS 9`, `WEAK-NATIVE 0`. An earlier x10 before the
  submit/register fix (`T428e_rep10.log`) had one native `tcp_echo_poll` timeout, which led to the orphan table; after
  it the native exe ran 125 times (5 parallel loops x 25) and the other three programs 32 times each under the same
  load with no failure or hang.
- Suites after the fixes, bundles regenerated in the snapshot
  (`python .claude/skills/axiom-tasks/scripts/bundles.py regen --root build-snap-T428e`):
  `axtest.py -j 2 std/async/ conformance/p11/ perf/p11_executor`: `TOTAL 356 PASS 356 FAIL 0`, `WEAK-NATIVE 0`
  (`_workspaces/T428e_suites2.log`). The first run of the same selection (`T428e_suites.log`) had 6 FAIL, all
  `check_*_bundles.test` "bundles out of date" because the std files of this task had not reached the snapshot's
  generators (see below); regenerating fixed them.
- Gate: `python tools/taskgate.py --task T428e --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2`
  (`_workspaces/T428e_taskgate.log`): `TOTAL 355 PASS 355 FAIL 0`, smoke-check OK, exit 0.

## Notes for the orchestrator
- `std/async/executor.ax`, `std/async/reactor.ax` and `taskgroup_async_io.ax` are under the task's `locks:` only, and
  `taskctl snapshot` copies only files under `paths:` ("skip ... under the task's locks only"). I copied the three
  files into `build-snap-T428e` by hand and regenerated the bundles there; a fresh `taskctl snapshot T428e` will drop
  them again. They are listed under "Files changed" because they are this task's change set (`paths:` should have
  listed them).
- Decisions (architect to fold into ADR/SPEC-34): reactor turn interval 32 (same as `LocalExecutor`), blocking-turn
  ownership flag in `ExecutorInner`, orphan-event table in `Reactor`, FIFO local pop on the 61-poll tick,
  `block_on` wait capped at 1 ms.

## Follow-ups
- `TimerWheel.is_empty()`/`active_count()` (`std/async/timer.ax`) still read `active` without the wheel lock. The
  reactor works around it by taking the wheel lock itself; a locked `is_empty` in `timer.ax` would let `has_pending_work`
  drop the duplicated lock helpers.
- Compiler (typeck) false positive, not minimised: in an `async fn` loop
  `match fut.await { Result.Ok(s) => return Option.Some(s), Result.Err(_) => {} }` followed by further statements,
  `axiomc2 check` reports `AX_TYPE_UNREACHABLE` on the statement after the `match` (seen in `connect_retry`, the tests
  use a non-returning form). Architect to file it against typeck.
- `aio_submit_*` before `register_op` in `std/net/mod.ax` / `std/io/async_io.ax` stays a window; the orphan table makes
  it harmless, a submit-after-register order would remove it (those files are outside this task).

## Files changed
- std/async/reactor.ax
- std/async/executor.ax
- tests/conformance/p11/e11_6_async_io/taskgroup_async_io.ax
- tests/std/async/executor_reactor_mt/tcp_echo_poll.ax
- tests/std/async/executor_reactor_mt/yield_spin_udp.ax
- tests/std/async/executor_reactor_mt/timers_io_poll.ax

STATUS: COMPLETE round=0
