# T428s report — oracle `aio_wait` blocks (or reports a deadlock) instead of a spurious wakeup

## Root cause
`compiler/interp/oracle.ax`, intrinsic `aio_wait`: when no completion was queued and the reactor was not woken, it
advanced the virtual clock only for `timeout_ns > 0` and then returned 0 for every timeout. An infinite wait
(`timeout_ns < 0`, `Reactor.turn(None)`) was therefore a spurious wakeup, and a finite wait never let another oracle
thread deliver its completion or wake first. The oracle could never show the native "block until an event".

## Change (architect decision of 2026-11-30, ADR-0002 host interface semantics)
- `oracle.ax`
  - The non-blocking part of the wait (deliver pending simulated recvs, reap queued completions, consume a wake) moved
    into `oracle_aio_wait_try`.
  - `OracleAioState.epoch` is bumped by every aio intrinsic call. `pub oracle_aio_epoch` and `pub oracle_aio_poll_wait`
    let the scheduler re-attempt a parked wait.
  - `aio_wait` when nothing is deliverable:
    - `timeout == 0` returns 0, as before.
    - Under the cooperative scheduler, as a top-level call of a scheduler thread (`aio_block_allowed`), any other
      timeout requests a park (`aio_block_req`).
    - Single-threaded (no scheduler): `timeout > 0` advances the clock and returns 0, as before; `timeout < 0` stops
      with the deadlock report.
    - A nested evaluation that the scheduler cannot park keeps the old model, as a defensive fallback.
- `interp.ax` (scheduler, SPEC-32 AXS-SYNC-004)
  - New thread state `SCHED_STATE_BLOCKED_AIO`. `sched_step_thread` parks the thread at the call's continuation and
    records the reactor, `events_out`, `max_events`, the epoch and the deadline (`virtual_ns + timeout` for
    `timeout > 0`; it reuses the futex deadline fields).
  - `sched_poll_aio_waiters` runs on every scheduler iteration and after every all-blocked clock advance:
    - It re-attempts a parked wait only when the aio epoch moved. A completion or wake completes the wait with that
      result.
    - A reached deadline returns 0.
    - Threads are visited in table order, so the result is deterministic (INV-DET-003).
  - Parked AIO deadlines count in the all-blocked "advance to the earliest deadline" step.
  - When no thread is runnable and no deadline exists, the existing deadlock report stops the run. A parked infinite
    wait counts as a blocked thread.
- `value.ax`
  - New fields `InterpOracleState.aio_block_allowed` and `aio_block_req`, initialised to false.
  - The deadlock message and reporter moved here as `pub interp_report_deadlock`, so `oracle.ax` can use it.
    `sched_report_deadlock` delegates to it. The text (`deadlock detected: all interpreter threads are blocked`), the
    code and exit 124 are unchanged. The now-unused `AX_DRIVER_INTERP_STEP_LIMIT` import was dropped from `interp.ax`.

## Tests (tests/run/async/oracle_aio_wait/)
| test | modes | checks | pre-change compiler (T428r snapshot, interp) |
|---|---|---|---|
| wake_from_thread.ax | interp native | infinite and 10 s waits return 0 only after the other thread's wake, which comes after its 20 ms sleep; the 10 s wait returns early | `inf_waited=0 tmo_waited=0` (FAIL) |
| recv_from_thread.ax | interp native | infinite wait on a pending TCP recv completed by data another thread sends after 20 ms: recv=5, data, no empty returns | `empty_returns=1` (FAIL) |
| timeout_zero_and_positive.ax | interp native | `timeout 0` non-blocking; a wake is consumed; `timeout > 0` returns 0 after the timeout | same output (unchanged behaviour, guard) |
| deadlock_single_thread.ax | interp (oracle-only) | infinite wait with nothing pending: exit 124 + deadlock message | printed `after n=0`, exit 0 (FAIL) |
| deadlock_all_threads_waiting.ax | interp (oracle-only) | child parked in an infinite wait, main joins it: deadlock | printed `child woke n=0 / joined 0` (FAIL) |
| interp_repeat.test | exec | each .ax above, 20 consecutive `run --interp`: identical exit + stdout, equal to the directives | n/a |

The native legs check stdout + exit code (WEAK-NATIVE 0).

## Results
| run | result |
|---|---|
| `build_axiomc.py --out build-T428s` | BUILD-AXIOMC OK; FIXED-POINT (O1) OK, axiomc2 == axiomc3 sha256 dad109a8…; STAGE0-GUARD OK |
| axtest `run/async/oracle_aio_wait` (`--no-cache -j 2`) | TOTAL 12 PASS 12, WEAK-NATIVE 0 (includes the 20-run determinism check) |
| axtest `std/async/ run/async/ conformance/p11/ ui/async/` (`--no-cache -j 2`, all modes) | TOTAL 570 PASS 570 FAIL 0, WEAK-NATIVE 0 (`_workspaces/T428s_suites.log`) |
| `taskgate.py --task T428s -j 2` | see "Taskgate" below |

## Tests whose behaviour changed
- No existing test in the listed async groups changed outcome: all 570 results pass. Nothing passed only because of the
  spurious wakeup (std's `LocalExecutor` / `Executor` drivers cap their reactor waits since T428f, and those finite
  waits now park and are woken by the other thread or expire on the virtual clock).
- The changed behaviour is visible only in the new tests above.
- `qa_cross_thread_wake.ax` (T428f) still passes in all three modes.

## Notes
- A parked wait whose reactor is destroyed meanwhile completes with -4.
- Under the scheduler, the virtual clock advances to a parked wait's deadline only when no thread is runnable. This is
  the same rule as futex deadlines: a thread that spins forever with `thread_yield` would delay a finite wait's
  timeout. No current test does that.

## Files changed
- compiler/interp/interp.ax
- compiler/interp/oracle.ax
- compiler/interp/value.ax
- tests/run/async/oracle_aio_wait/wake_from_thread.ax
- tests/run/async/oracle_aio_wait/recv_from_thread.ax
- tests/run/async/oracle_aio_wait/timeout_zero_and_positive.ax
- tests/run/async/oracle_aio_wait/deadlock_single_thread.ax
- tests/run/async/oracle_aio_wait/deadlock_all_threads_waiting.ax
- tests/run/async/oracle_aio_wait/interp_repeat.test
- tests/run/async/oracle_aio_wait/interp_repeat.py
- _workspaces/reports/T428s-report.md

## Taskgate
`python tools/taskgate.py --task T428s --compiler build-T428s/axiomc2.exe --build-dir build-T428s --exclude-requires axiom0-internal -j 2`
(log `_workspaces/T428s_taskgate.log`). I ran it in the main working tree, not in a `taskctl snapshot`, because the
snapshot only copies dirty files under `paths:`, and this task's compiler change is under `locks:` (`compiler/interp`).

- Result: `TOTAL 1062 PASS 1056 FAIL 6`; archcheck clean (252 files, 0 violations); `WEAK-NATIVE: 15 in the run; 0 in
  the task's own/changed tests`; `TASKGATE T428s exit=1`.
- All 6 failures are outside this task:
  - 5 × `selfhost/{driver,interp,interp_opt,obj_link_driver,opt}/bundles_current.test`: the committed selfhost bundles
    differ from bundles regenerated from the changed `compiler/interp/*.ax` sources. This is expected: the harness
    regenerates the bundles in the snapshot and at accept, and agents must not touch them.
  - `opt/optir_verify_bounds/strict_probe_bce.test`: this test belongs to task T549, which is still in progress. Its
    directory `tests/opt/optir_verify_bounds/` is untracked in the main tree, and the modified
    `tests/run/opt_alias/qa_t545_strict_interp.py` it runs is also T549's. It timed out after 3300 s running
    `run --interp --step-limit 0` on T549's strict BCE bundle on the shared machine.
    - The 5 sibling strict probes in the same directory passed in the same run.
    - That program does not use the aio intrinsics; the only per-step cost T428s adds is a scan of the scheduler
      thread table, and only in programs that use host threads.
    - The file has since been removed from the tree by T549, so it cannot be re-run here.
    - Note: because the build was made in the main tree, it also contained T549's uncommitted
      `compiler/opt/optir/mod.ax`.
- The own tests (12 results), the affected `run/async`, `std/async`, `conformance/p11` and `ui/async` groups and the
  smoke set all pass (`run` 168 ids, `std` 68 ids, `ui` 24 ids, 0 failures).
- The QA gate should re-run in `build-snap-T428s` with the bundles regenerated.

STATUS: COMPLETE round=0
