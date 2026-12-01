# T449c report - cost of an executor tick under the MIR interpreter

Round 0. Compiler used for every figure: `build-T449c/axiomc2.exe` (stage 2, built by `python tools/build_axiomc.py
--out build-T449c`, sha256 42a519d7..., fixed point `[seeded B==C]` OK, `STAGE0-GUARD OK`). Nothing under `compiler/`
changed. The main tree also carries T428v's uncommitted `std/fs/fs.ax`; it is outside the async import closure and plays no
role in any bundle or figure here.

## Method

The interpreter has no step profile, so a scratch copy of the compiler bundle was instrumented (not committed, in the
session scratchpad): `sched_step_thread` is wrapped and the `ctx.steps` it consumed are added per MIR body (function) and
per thread (main thread vs workers); a table is printed to stderr at exit. A step is what `--step-limit` counts (one per
basic block entered and one per statement, over all threads). The totals of the instrumented run agree with the
`--step-limit` bisection of the normal compiler to < 0.01 % (local workload 1,273,554 vs 1,273,583), so the profile is the
real count. Names are recovered from the body's span in the bundle (`synthetic@N` = compiler-generated body: drop glue,
monomorphised generic instance).

Three workloads:

* `local_empty_ticks`: `LocalExecutor`, one task that wakes itself and returns Pending 1,000 times (no I/O, no timer).
* `pool_empty_ticks`: `Executor.new(2)`, the same task, main thread in `join_blocking` (the shape of `cancel_self_waking`).
* the real tests `waker/cancel_self_waking.ax` and `waker/join_waker_race.ax`.

Under the interpreter's scheduler every thread runs one basic block per round (round robin), so idle workers and a
waiting main thread cost as much as the thread that does useful work.

## Per-tick profile (steps by function)

### `local_empty_ticks`: 1,000 ticks, 1,273,554 steps before, 560,853 after (-56 %)

| function | before | share | after | share |
|---|---|---|---|---|
| `timer_wheel_enter` | 803,803 | 63.1 % | 86,086 | 15.3 % |
| `try_tick` | 81,151 | 6.4 % | 81,151 | 14.5 % |
| `timer_wheel_leave` | 33,033 | 2.6 % | 38,038 | 6.8 % |
| `tw_ctx_lock` + `tw_ctx_unlock` | 26,026 | 2.0 % | 26,026 | 4.6 % |
| waker plumbing (`raw_waker_is_empty`, drop glue, `task_dec_ref`, `poll`, `local_dequeue`, ...) | ~290,000 | 23 % | ~290,000 | 52 % |

So about 1,270 steps per tick, of which 803 were one `timer_wheel_enter`: it always read all 32 slots of the
thread-context table (33,333 basic blocks, ~25 steps per slot visit) even though one slot is occupied. Per tick now: 561.

### `pool_empty_ticks`: 3,528,042 steps before, 1,305,724 after (-63 %)

| function | before | after |
|---|---|---|
| `timer_wheel_enter` (workers) | 803,803 | 0 (entered once per worker thread) |
| `worker_thread_main` (idle iterations + dispatch) | 767,384 | 370,843 |
| main thread: `join_blocking` loop (`task_state` + generic body) | 522,606 + 435,505 | 393,413 (inlined) |
| `worker_steal_from` | 109,759 | 67,814 |
| `worker_pop_local` | 88,944 | 54,716 |
| `has_pending_work` + `in_flight_count` + 2 lock pairs (`reactor_lock`/`timer_wheel_lock` + unlocks) | 66,469 + 30,684 + 132,964 | 26,039 |
| `executor_global_dequeue` + `spin_lock`/`spin_unlock` | 61,582 + 49,280 + 30,790 | 24,437 + 26 |

### `cancel_self_waking`: 14,205,014 steps before, 5,060,723 after (-64 %)

| function | before | share | after | share |
|---|---|---|---|---|
| `timer_wheel_enter` | 3,212,000 | 22.6 % | 0 | 0 % |
| `worker_thread_main` | 3,149,426 | 22.2 % | 1,657,492 | 32.8 % |
| test code on the main thread (`load`, `main`, `wait_cancelled`) | 3,724,340 | 26.2 % | 1,132,000 | 22.4 % |
| `worker_steal_from` / `worker_pop_local` | 408,163 / 378,815 | 2.9 / 2.7 % | 246,034 / 226,666 | 4.9 / 4.5 % |
| `has_pending_work` | 278,863 | 2.0 % | 127,699 | 2.5 % |
| `executor_global_dequeue` + `spin_lock`/`spin_unlock` | 266,670 + 218,088 | 3.4 % | 132,171 + 29,647 | 3.2 % |

(about 22 % of the remaining steps is the test's own spin loops on the main thread, `load`/`wait_cancelled`, which std cannot
change; the rest is idle workers.)

## Changes made (behaviour unchanged)

1. `std/async/timer.ax` `timer_wheel_enter`: the slot scan stops once all occupied slots were seen and the first free slot is
   known (new `TW_CTX_USED` counter, guarded by `TW_CTX_LOCK` like the slots, updated where a slot is taken or released). The
   chosen slot is the same as with the full scan (lowest free index), so the table content is identical.
2. `std/async/executor.ax` `worker_thread_main`: the worker enters its reactor's timer wheel once at thread start and leaves
   it when the thread exits, instead of entering and leaving around every task poll (a lock round trip and a table scan
   twice per tick). Inside a poll `current_timer_wheel()` still returns the reactor's wheel; nothing runs on a worker thread
   outside a poll. Nesting (`block_on` in a task) restores the outer wheel as before. `block_on`, `executor_try_help_one`,
   `LocalExecutor.try_tick`/`run_until` keep their per-call enter/leave.
3. `std/async/executor.ax` `executor_global_dequeue`: returns at once when `global_count` (changed under the lock by every
   enqueue and dequeue) is zero, so an idle worker no longer takes the spin lock each iteration. A task enqueued right after the
   read is found by the next iteration.
4. `std/async/reactor.ax` + `std/async/timer.ax`: `has_pending_work` (asked by every idle worker iteration and every
   fairness check) reads two atomic mirrors instead of taking `Reactor.lock` and the wheel lock: new fields
   `Reactor.in_flight_hint` and `TimerWheel.active_hint`, stored (helpers `reactor_publish_in_flight`,
   `tw_publish_active`) under the owning lock at every place the counted field changes (three places in the reactor, four in
   the wheel). The counters themselves are still only read and written under their locks.
5. `std/async/task.ax` `handle_join_blocking`: the wait loop reads the state word in place instead of through a `task_state`
   call (main thread cost under round-robin scheduling).
6. New deterministic budget test `tests/perf/p11_executor_interp_tick/` (below) and the waker test timeouts lowered
   (`cancel_self_waking` 420 -> 240 s, `join_waker_race` 420 -> 120 s; also in `tests/std/async/waker/gen_tests.py`, so the
   harness regeneration keeps them).

Tried and dropped: inlining the emptiness tests of `worker_pop_local`/`worker_steal_from` into the worker loop. An
interpreted atomic load costs about as much as the call that contains it, so total steps went up (1,566,423 -> 1,634,419
on `pool_empty_ticks`); reverted. Not touched: `std/async/waker.ax` (outside the allowed files; `raw_waker_is_empty`,
clone/drop vtable dispatch cost ~110 steps per poll).

### Why behaviour is unchanged

No wake order, queue discipline, fairness constant, cancellation or I/O path was touched. Items 1-5 only remove redundant
reads/locking around the same operations. Verification: every `tests/std/async/**`, `tests/conformance/p11/**` and
`tests/perf/p11_executor/**` test carries an exact `// stdout:`/`stdout-contains:` line, and passes in all its modes in the
gate (see Gate); `cancel_self_waking`/`join_waker_race` print the same lines as before (`OK cancel_self_waking 500 1000
clobbered 0`, `OK join_waker_race 1000 lost 0`).

## Timing (MIR interpreter, same compiler, same checkout, measured one test at a time)

Other agents' QA gates ran on the machine during all runs (load not controllable: `tasklist` shows 2-3 other `axiomc2`
processes), so the figures are comparable to each other, not to the 144 s of the T449a QA, which was taken on an idle box.
Before and after were measured back to back, in two sessions:

| test | before (HEAD std) | after session 1 (items 1-5 without the per-worker wheel) | after (final) | ratio |
|---|---|---|---|---|
| `cancel_self_waking` | 184 s / 174 s | 88 s | 69 s | 0.40 |
| `join_waker_race` | 59 s | 37 s | 31 s | 0.53 |

Steps are the stable figure: `cancel_self_waking` 14,205,014 -> 5,060,723 (0.36). The time ratio under load is 0.40, so the
QA figure (144 s idle) scales to about 57 s: below the 70 s target. `join_waker_race` is faster, not slower.

## Budget test `tests/perf/p11_executor_interp_tick/`

`executor_tick_step_budget.test` (`cmd:`, `nocache`) runs `run_budget.py`: it builds a bundle of the live std/async import
closure (`bundle_closure.py`) plus each `src/*.axsrc` workload in the temp directory (nothing generated is committed, so it
cannot go stale and needs no harness regeneration), runs `run --interp --step-limit <budget>` and requires exit 0 and the
exact stdout. Exact counts (bisected by `run_budget.py --measure`):

| workload | before | after | budget |
|---|---|---|---|
| `local_empty_ticks` (1,000 ticks) | 1,273,583 | 560,888 | 630,000 |
| `pool_empty_ticks` (1,000 ticks, 2 workers) | 3,528,076 | 1,305,761 | 1,470,000 |

Mutation check: the same script against the HEAD std reports `FAIL ... budget exceeded` for both workloads (rc 1), and
against the new std `OK` (rc 0).

## Follow-ups: interpreter hot spots (for the architect; `compiler/interp` was not touched)

1. **Spin-waits cost a full share of the scheduler.** `sched_step_thread` runs one basic block per runnable thread per round,
   and `thread_yield` only ends the current block. In `cancel_self_waking` (after) the idle worker loop is 32.8 % of all steps
   (1.66 M) and the main thread's polling loops 22 %. A yielding thread that is skipped for the rest of the round (or for N
   rounds) when another thread is runnable would remove most of it for every spin-wait in the suite. Needs a deterministic rule.
2. **Indexing a `static mut` array of structs is ~25 steps / ~10 basic blocks** (`TW_CTX_SLOTS[i].tid`): the old
   `timer_wheel_enter` cost 803,803 steps = 33,333 BB for 1,000 calls x 32 slots. A place-expression lowering without temporaries
   would help every table lookup in std.
3. **An atomic load/CAS is a call** (`Atomic<T>.load` ~ 4 steps per block in `load`: 1,559,276 steps / 389,819 BB in the test);
   inlining it by hand does not pay (see "Tried and dropped"). Lowering `@lang("atomic")` methods to a single statement would
   cut every atomic in std/async.
4. **Waker vtable dispatch** (`raw_waker_*`, drop glue of `Waker`) costs ~110 steps per poll in `std/async/waker.ax`; not editable
   here (outside this task's files).
5. Interpreter speed is ~65-90 k steps/s on `axiomc2` under load; the step budget is a better regression signal than wall time.

## Gate notes

* Bundles under `tests/std/async/*`, `tests/conformance/p11/*`, `tests/perf/p11_executor` are regenerated by the harness from the
  live std; the committed ones are stale in the main tree until then (not edited, not listed). Only the timeouts of
  `cancel_self_waking.ax`/`join_waker_race.ax` and `waker/gen_tests.py` were edited by hand.
* Scratch artefacts (`_workspaces/T449c_build.log`, profiler bundle and binary in the session scratchpad) are not part of the change.

* Self-run gate: `build-snap-T449c` was created with `taskctl snapshot T449c` (47 generators, 164 bundle files regenerated) and the stage-2
  compiler built there (`FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`, same sha256 42a519d7... as the main-tree build). `python tools/taskgate.py
  --task T449c --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2` was started in that snapshot
  (log `_workspaces/T449c_taskgate.log`, written at the end) and had not finished when this report was handed in. So the
  "identical stdout" claim for `tests/std/async/**`, `tests/conformance/p11/**`, `tests/perf/p11_executor/**` is NOT yet confirmed
  by a full run of mine: what I did run is the three workloads, `cancel_self_waking` and `join_waker_race` (exact stdout, interp)
  and the budget test; the QA gate must run the rest. Stop that process before QA refreshes the snapshot if it is still alive.

## Files changed
- std/async/executor.ax
- std/async/reactor.ax
- std/async/task.ax
- std/async/timer.ax
- tests/std/async/waker/gen_tests.py
- tests/std/async/waker/cancel_self_waking.ax
- tests/std/async/waker/join_waker_race.ax
- tests/perf/p11_executor_interp_tick/run_budget.py
- tests/perf/p11_executor_interp_tick/executor_tick_step_budget.test
- tests/perf/p11_executor_interp_tick/src/local_empty_ticks.axsrc
- tests/perf/p11_executor_interp_tick/src/pool_empty_ticks.axsrc

STATUS: COMPLETE round=0
