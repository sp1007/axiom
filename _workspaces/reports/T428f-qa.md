# T428f QA report

## Round 0

Gate model: sonnet. Snapshot `build-snap-T428f` (HEAD b724186a + the 7-file change set; bundles regenerated, 47 generators / 164 files, no BUNDLES FAILED). Compiler rebuilt in the snapshot: `python tools/build_axiomc.py --out build --root . --stage 2` -> `BUILD-AXIOMC OK` (`_workspaces/T428f_qa_build.log`).

### Checks performed

1. `taskctl.py changes T428f`: stages the report, `std/async/{executor,timeout,timer}.ax`, `tests/conformance/p11/e11_6_async_io/timeout_adapter_io.ax`, `tests/std/async/timeout_io_block_on/{executor_block_on,local_executor}.ax`. No REFUSED line. Report ends with `STATUS: COMPLETE round=0`.
2. Task-gate (`python tools/taskgate.py --task T428f --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2`, log `_workspaces/T428f_qa_taskgate.log`, JSON `build-snap-T428f/_workspaces/artifacts/taskgate-T428f.json`, 3395 s):
   - affected set: 402 ids (every test referencing the public names / modules `Executor`, `LocalExecutor`, `Future`, `Drop`, `Send`, `std.sync.atomic`, `std.future`, `std.thread`, ... that the three std/async files export or import; includes all of `std/async/**`, `conformance/p11/**`, `perf/p11_executor`, `std/net`, `std/io`, `std/fs`, `ui/async`, `ui/concurrency`, selfhost groups, `std/async/executor_reactor_mt/**` = 6 ids, all PASS), own 5 ids, smoke 35 ids (seed 868347634; includes `run/str/hello.ax`, `ui/typeck/type_unknown.ax`, `diff/002-arithmetic.ax`).
   - `TOTAL 1088 PASS 1082 FAIL 5 SKIP 1 XFAIL 0`. The 5 FAILs are exactly my own adversarial tests (below); everything else passes. archcheck clean (252 files, 0 violations). `WEAK-NATIVE: 3 in the run; 0 in the task's own/changed tests`. No UNMATCHED / UNRESOLVED / CACHE-MISMATCH.
3. Native evidence (4a): the three engineer tests have exact `// stdout:` directives, so native legs compare bytes. Spot proof: in the snapshot only, `local_executor.ax` expectation `timed_out=1` mutated to `timed_out=0` -> FAIL in interp, native and native-O1 (`axtest.py --no-cache std/async/timeout_io_block_on/local_executor.ax`); restored (byte-identical to the main tree).
4. HEAD reproduction (the three std files swapped back to HEAD in the snapshot, then restored and `cmp`-verified identical to the main tree): `local_executor.ax` native and native-O1 -> `TIMEOUT did not finish within 60s`; `timeout_adapter_io.ax` native and native-O1 -> `TIMEOUT within 90s`; `executor_block_on.ax` native passes on HEAD (the 1 ms cap of T428e already covers `Executor.block_on`; only its `registered=` check fails). The interp legs of `local_executor.ax` on HEAD complete (only `registered=0` differs). So "native fails on HEAD" holds for the LocalExecutor tests.
5. Flakiness: 5 consecutive runs, `-j 2`, `--no-cache`, of `local_executor.ax`, `executor_block_on.ax`, `qa_deadline_reexport.ax`, `timeout_adapter_io.ax` (3 modes each): `TOTAL 12 PASS 12` x5, `WEAK-NATIVE 0`. No hangs.
6. Code review:
   - `Deadline` move: `std.asyn.timeout.Deadline`, `std.asyn.Deadline` and `std.asyn.timer.Deadline` name the same type (my test `qa_deadline_reexport.ax` passes in interp/native/native-O1).
   - `BlockOnWake` refcounting is sound: the `Context` waker holds one reference (dropped by `Waker.drop` on return), each clone stored in a timer/I-O slot holds one, `wake` = `wake_by_ref` + drop. The flag is cleared before each poll and swapped after `try_tick`, so a wake that occurs during poll or tick is not lost; a wake during `turn` is followed by a re-poll anyway. No leak seen (`timers=0`, `inflight=0` in all tests).
   - `SleepFuture` registers the waker of the first pending poll only (pre-existing behaviour); `Timeout` now inherits it. Note only: a combinator that polls a `Timeout` with different wakers on successive polls would wake the stale one.
   - Rule 3 (oracle): not a FAIL, see below.

### Findings

**F1 (FAIL) - the deadline timer is not cancelled on completion, only on drop.**
`std/async/timeout.ax:57-72` (`Timeout.poll`): on `Poll.Ready(val)` from the inner future the embedded `SleepFuture` stays registered in the wheel until the `Timeout` itself is dropped. Rule 1 of the task and the report's own summary say "cancelled on completion and on drop"; the engineer's tests only count timers after `block_on` has consumed and dropped the future, so they cannot see this.
Repro (my test `tests/std/async/timeout_io_block_on/qa_timeout_cancels_on_completion.ax`, all three modes): poll `with_timeout_ms(5000, Countdown{left:1})` by hand under `timer_wheel_enter`; poll 1 -> Pending, `active_count()==1`; poll 2 -> `Ready(Ok(7))`, `active_count()` is still 1 (`cancelled_on_ready=0`, expected 1). After the drop it is 0. The expiry path (`cancelled_on_expiry=1`), the immediate-ready path and the drop path are fine.
Impact: a completed `Timeout` that is kept alive (stored in a struct, `select`-style loops) leaves a live wheel entry whose deadline later wakes the driver spuriously and keeps `has_pending_work()` true.
Fix hint: add a `SleepFuture` cancel method (timer.ax) and call it from the `Ready(Ok)` arm of `Timeout.poll` (`registered=false` makes the later `Drop` a no-op, so no double cancel).

**F2 (FAIL) - latency regression: `LocalExecutor.block_on` of a `Timeout` around a future woken by another OS thread now waits for the whole deadline.**
`std/async/executor.ax` `LocalExecutor.run_until` (~lines 366-378): when a timer exists the driver does `turn(Some(delay))` with the full delay; a wake from another thread only sets the flag and cannot interrupt the reactor wait. The 1 ms cap (`REACTOR_IDLE_WAIT_NS`) is applied only when there is no timer (the report says so), whereas `Executor.block_on` caps at `min(delay, 1 ms)` always.
Repro (my test `tests/std/async/timeout_io_block_on/qa_cross_thread_wake.ax`): `LocalExecutor.block_on(with_timeout_ms(3000, rx.recv()))`, a `std.thread.spawn` thread does `try_send(42)` after 100 ms. Native: result is correct but arrives after 3.1 s (`fast=0`, `ok=1`); the same program built against the HEAD `timeout.ax/timer.ax/executor.ax` finishes in 0.19 s (`fast=1`), because without a timer HEAD's driver spins on `thread_yield`. Interp: fast (see rule 3 note). So a scenario that worked on HEAD now stalls up to the deadline (here 3 s, any deadline in practice).
Fix hint: in `run_until` bound the blocking turn by `min(next_timer_delay, REACTOR_IDLE_WAIT_NS)` exactly as `Executor.block_on` does (the flag then makes the next iteration re-poll).

**Rule 3 / oracle (not a FAIL, documented follow-up with the cause now identified).** The report did not investigate. QA finding: `compiler/interp/oracle.ax` (~3069-3130), host intrinsic `aio_wait` returns 0 immediately when no completion is queued and `timeout_ns <= 0` (only `timeout_ns > 0` advances the virtual clock). A reactor `turn(None)` (`timeout_ns = -1`) therefore never blocks in the oracle, so the oracle never exhibits the native "wait forever" (HEAD interp leg of `local_executor.ax` completes). This is an oracle-vs-native semantic deviation (an infinite wait is modelled as a spurious wakeup) and also why `qa_cross_thread_wake.ax` is fast in interp but slow natively. The task acceptance list does not contain rule 3 and the oracle is outside the task's paths, so it does not make an acceptance criterion unmet; the architect should file an oracle task (infinite `aio_wait` with no events and nothing runnable must either block on host threads or be reported).

### Acceptance criteria
- New tests pass in interp, native, native-O1 with WEAK-NATIVE 0 and native fails on HEAD: met (own tests).
- `tests/std/async/**`, `tests/conformance/p11/**` pass; repeated runs at `-j 2`: met (taskgate affected set + 5 repeats).
- Rule 1 "cancelled on completion": NOT met (F1). Rule 2 "driver never blocks while a wake is pending / works under every driver": regressed for cross-thread wakes (F2).

### Files changed
- tests/std/async/timeout_io_block_on/qa_timeout_cancels_on_completion.ax
- tests/std/async/timeout_io_block_on/qa_cross_thread_wake.ax
- tests/std/async/timeout_io_block_on/qa_deadline_reexport.ax

Round 0 note: the first two FAILed by design (F1, F2); the third passed.

### Follow-ups
- Architect: oracle `aio_wait` infinite-wait deviation (above); SPEC-34 AXS-EXEC-024 sentence proposed by the report (deadline adapter registers with the wheel, `run_until` uses a flag waker).
- Optional: the stale-waker note for `SleepFuture` (first waker only) if combinators with per-poll wakers appear.
- Processes started by QA have finished; no axiomc2/python test processes of this gate remain.

VERDICT: FAIL round=0

## Round 1

Snapshot `build-snap-T428f` refreshed by the orchestrator (HEAD b724186a + 11 files; the main-tree `std/async/{timeout,timer,executor}.ax` are byte-identical to the snapshot copies; `taskctl.py changes T428f` lists report, QA report, the 3 std files and the 6 test files, no REFUSED line). The std-only change reuses the round-0 compiler build (compiler sources unchanged).

### Re-verification of the round-0 findings
- **F1 fixed.** `SleepFuture.cancel()` (timer.ax) clears `registered` after cancelling the wheel entry, so the later `Drop` is a no-op (no double cancel); the `Ready(Ok)` arm of `Timeout.poll` calls it. `qa_timeout_cancels_on_completion.ax` now passes in interp, native and native-O1 with `cancelled_on_ready=1`; the expiry, immediate-ready and drop paths still pass.
- **F2 fixed.** `LocalExecutor.run_until` now waits `min(next_timer_delay, REACTOR_IDLE_WAIT_NS)` like `Executor.block_on`. Native `qa_cross_thread_wake.ax`: `ok=1 fast=1 sent=1`, 0.27 s wall (round 0: 3.1 s; HEAD: 0.19 s). Live-proof: mutating its expectation to `fast=0` in the snapshot only makes interp, native and native-O1 FAIL; restored (byte-identical to the main tree).
- **Engineer's edit of my test (deadline 2 ms -> 40 ms, sleep 10 ms -> 80 ms) keeps the intent.** The case still creates a Timeout with a deadline that has not expired at the first poll (pending + exactly one timer registered), lets the deadline pass while the inner future is still pending, and checks `Ready(Err)` with the wheel empty before the drop. The 2 ms value was fragile in interp (slow first poll); expectations are unchanged. Remaining margin: the first poll must happen within 40 ms of creation; 8 repeated runs in all modes showed no flake.

### Gate runs
- `python tools/taskgate.py --task T428f --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2` (log `_workspaces/T428f_qa_taskgate_r1.log`, 3171 s): own 6 ids / 18 results all PASS; affected 403 ids / 1033 results (incl. `tests/std/async/executor_reactor_mt/**` 6 ids, `std/async/**`, `conformance/p11/**`, `perf/p11_executor`, `std/net`, `std/io`, `std/fs`, `ui/async`, `ui/concurrency`, selfhost groups) 1032 PASS + 1 SKIP; smoke 35 ids (seed 4019756767) 56 PASS. `axtest TOTAL 1089 PASS 1088 FAIL 0 SKIP 1 XFAIL 0`; `Failing ids: none`, `BASELINE OK`; archcheck clean (252 files, 0 violations); `WEAK-NATIVE: 3 in the run; 0 in the task's own/changed tests`; no UNMATCHED / UNRESOLVED / CACHE-MISMATCH; `TASKGATE T428f exit=0`.
- Repetition: 8 consecutive runs at `-j 2 --no-cache` of `std/async/timeout_io_block_on` (5 tests) + `std/async/executor_reactor_mt` (6 tests) + `conformance/p11/e11_6_async_io/timeout_adapter_io`: each `TOTAL 36 PASS 36 FAIL 0`, `WEAK-NATIVE 0`. No hang, no flake.

### Acceptance
- New tests pass in interp, native and native-O1 with WEAK-NATIVE 0; native fails (timeout) on HEAD (round 0 evidence): met.
- `tests/std/async/**` and `tests/conformance/p11/**` pass, repeated runs clean: met.
- Rule 1 (cancel on completion and drop), rule 2 (flag waker, no blocking while a wake is pending, bounded wait): met.
- Rule 3 (oracle `aio_wait` returns immediately for an infinite wait) remains an architect follow-up (see Round 0), not an acceptance item.

### Files changed
- tests/std/async/timeout_io_block_on/qa_timeout_cancels_on_completion.ax
- tests/std/async/timeout_io_block_on/qa_cross_thread_wake.ax
- tests/std/async/timeout_io_block_on/qa_deadline_reexport.ax

No test processes of this gate remain running.

Round 1 verdict: PASS.

## Round 1 (rebase)

REGATE after T428l (e49ab731: `std/io`, `std/env`, `std/process`, `std/text/*`) was accepted and a triage commit extended the baseline. Snapshot `build-snap-T428f` on HEAD 3b76bb81 + this task's 11 files; `taskctl.py changes T428f` lists the report, QA report, the 3 std files and 6 test files, no REFUSED line. The task's three std files were not touched by the new HEAD commits (no merge conflict, same content as the round-1 gate).

- Compiler rebuilt in the snapshot because std/io and std/text changed: `python tools/build_axiomc.py --out build --root . --stage 2` -> `BUILD-AXIOMC OK` (`_workspaces/T428f_qa_build_rb.log`, STAGE0-GUARD OK).
- `python tools/taskgate.py --task T428f --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2` (log `_workspaces/T428f_qa_taskgate_rb.log`, JSON `build-snap-T428f/_workspaces/artifacts/taskgate-T428f-rb.json`, 3128 s):
  - own 6 ids / 18 results: all PASS (engineer tests + my 3 QA tests, interp/native/native-O1).
  - affected 408 ids / 1047 results: 1046 PASS, 1 SKIP, 0 FAIL; includes `std/async/**`, `std/async/executor_reactor_mt/**` (6 ids), `conformance/p11/**`, `perf/p11_executor`, `std/io`, `std/net`, `std/fs`, `std/text`, `ui/async`, `ui/concurrency`, selfhost groups (the std/io / std/text changes of T428l are covered by the same grep-derived affected set).
  - smoke 35 ids / 56 results: all PASS.
  - `axtest TOTAL 1103 PASS 1102 FAIL 0 SKIP 1 XFAIL 0`; `Failing ids: none`; `BASELINE OK`; archcheck clean (252 files, 0 violations); `WEAK-NATIVE: 3 in the run; 0 in the task's own/changed tests`; cache verification sample 20 of 21 hits, mismatch none; no UNMATCHED / UNRESOLVED / CACHE-MISMATCH; `TASKGATE T428f exit=0`.
- Manual adversarial steps were not repeated (round 0/1 evidence stands: F1 and F2 fixed and live-proven, 8/8 repeated `-j 2` runs clean).

### Files changed
- tests/std/async/timeout_io_block_on/qa_timeout_cancels_on_completion.ax
- tests/std/async/timeout_io_block_on/qa_cross_thread_wake.ax
- tests/std/async/timeout_io_block_on/qa_deadline_reexport.ax

(unchanged since round 1; no new tests this round)

VERDICT: PASS round=1 (rebase)
