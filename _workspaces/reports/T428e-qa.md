# T428e QA

## Round 0

### Checks performed

1. **Report / change set.** Report ends with `STATUS: COMPLETE round=0`. `taskctl.py changes T428e` prints only `stage` lines
   (report, `std/async/executor.ax`, `std/async/reactor.ax`, `taskgroup_async_io.ax`, the three `executor_reactor_mt`
   tests); no `REFUSED`. The two std files and the conformance test are under `locks:` and match the report's
   `## Files changed`. No edit of a shared file (axtest, CMake, pipeline.c, codes.def). No compiler change, so no R7 / axiom0 scope issue.
2. **Snapshot.** `build-snap-T428e` is HEAD 2b7b7807 + the change set; the three locked files are byte-identical to the
   main tree (`cmp`). `bundles.py check --root build-snap-T428e -j 2`: 47 generators, 0 stale files, no "BUNDLES FAILED".
   `build/axiomc2.exe` is the HEAD compiler (this task changes `std/` only; std is read at run time via `--std-root`).
3. **Task gate** (inside the snapshot, `_workspaces/T428e_qa_taskgate.log`):
   `python tools/taskgate.py --task T428e --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --json-out _workspaces/artifacts/taskgate-T428e.json`
   -> exit 0, `TOTAL 358 PASS 358 FAIL 0 SKIP 0 XFAIL 0` (own 9, affected 300 results / 120 ids, smoke 58 results / 35 ids),
   archcheck clean (252 files, 0 violations), smoke-check OK, baseline OK, failing ids none, `WEAK-NATIVE 0` in own/changed
   tests (3 elsewhere in the run, none ours), cache `mismatch none`. No UNMATCHED / UNRESOLVED / MAP-NOTE / DEFERRED lines.
   Affected-set derivation: the changed std files `std/async/{executor,reactor}.ax` select the tests that reference
   their public names (rule `std: ... references public name ...`), plus the regenerated bundles under `tests/std/async/**`,
   `tests/conformance/p11/e11_5_executors`, `tests/perf/p11_executor` (changed test files). Smoke always-set (`run/str/hello.ax`
   = Xin chào thế giới, `ui/typeck/type_unknown.ax`, `diff/002-arithmetic.ax`, archcheck) included.
4. **Acceptance suites** (`_workspaces/T428e_qa_suites.log`): `axtest.py --no-cache -j 2 std/async/ conformance/p11/ perf/p11_executor`
   with my 3 extra tests: `TOTAL 365 PASS 365 FAIL 0`, `WEAK-NATIVE 0`.
5. **Native evidence (4a).** All 3 engineer tests and my 3 tests have `modes: interp native` (+ native-O1 by default),
   exact `// stdout:` lines, and the runner reports `WEAK-NATIVE 0`. Mutation spot-proof in the snapshot only:
   `sed -i 's/rounds=60 bad=0/rounds=61 bad=0/'` on `qa_udp_pingpong.ax` -> `FAIL ... [interp]`, `[native]`, `[native-O1]`
   "stdout differs at byte 27"; restored (`cmp` against main tree equal).
6. **Flakiness / hangs (concurrency).**
   - `axtest.py --no-cache -j 2 std/async/executor_reactor_mt` x5: 5/5 `TOTAL 18 PASS 18` (~23 s each).
   - `axtest.py --no-cache -j 2 std/async/executor_reactor_mt conformance/p11/e11_6_async_io/taskgroup_async_io` x20 more:
     20/20 `TOTAL 21 PASS 21` (25 repeated runs in total, plus the engineer's 10).
   - Native stress: 7 native exes (3 engineer tests, taskgroup test, my 3) built once, 4 parallel bash loops x 15 iterations
     = 60 runs of every exe under CPU load, `timeout 60` each: 0 failures, 0 hangs (script in the session scratchpad,
     `stress.sh`).
7. **Fails-on-HEAD proof for my tests** (scratch std root with the two HEAD files, same compiler):
   `qa_spin_timer` hangs (native killed at 25 s, interp 120 s timeout); `qa_udp_pingpong` interp
   `AX_UNSAFE_INTERP_UB: unsynchronized data race on ordinary memory` (the F4 read in `in_flight_count`); `qa_block_on_spin`
   passes on HEAD (kept as a guard for the new `block_on` ownership/fairness path, not a regression proof).
8. **Code review of the concurrency changes** (`git diff HEAD -- std/async`):
   - *Lock ordering.* `Reactor.lock` is never held while taking `TimerWheel.lock`: `has_pending_work` takes the reactor lock
     inside `in_flight_count()` and releases it, then takes the wheel lock; `turn` holds the reactor lock only around the
     event loop and calls `next_expiration_delay_ns`/`advance_to` (wheel lock) outside it; wakers are fired outside the
     lock. No nesting, so no ordering cycle. Every cross-thread counter read (`in_flight_count`, `zombie_count`,
     `reclaimed_zombie_count`, `shutdown` drain loop) is under `Reactor.lock`; the wheel `active` read is under the wheel lock.
   - *Orphan table.* Bounded: 16 -> doubling -> `MAX_ORPHAN_EVENTS = 256`; beyond that the oldest entry is shifted out
     (never unbounded growth); freed in `shutdown`. Op ids are unique, so a stale entry (e.g. a duplicate event for an op
     already reclaimed) can never be claimed by a different op; it is only evicted FIFO. A genuine orphan is claimed within
     one submit->register window, so eviction would need 256 newer strays in that window (not reachable with a small worker
     count) -- accepted as a documented bounded loss, see note N1. `claim_orphan` marks the slot Completed without
     incrementing `in_flight_count`, consistent with the `turn` path that decrements on completion.
   - *Fairness.* `REACTOR_TURN_INTERVAL = 32` non-blocking `turn(Some(0))` guarded by `has_pending_work`; at most one
     blocking turn owner (`reactor_turn_owner` CAS, released on every path including `block_on`); non-owners yield. `block_on`
     wait is capped at 1 ms (its own waker is null). The every-61-polls tick now falls back to `worker_steal_from(w)` on the
     worker's own deque: same CAS-on-head protocol as thieves, so it is safe against concurrent steals.
9. **taskgroup_async_io.ax (Executor.new(2), connect retry).** The checks that define the test are unchanged: exact `stdout:`
   line, `bad`, `live_before == 1` (the straggler is the single live child), `untouched` destination memory of the cancelled
   read, `Cancelled` count. The loop moved from `next_blocking` to `try_next` + 200 us sleep (an empty group would spin until
   the test timeout instead of `break`; not a weakening). Added `observed` guard is partly tautological (`p || !p`), see N2;
   the real evidence that `main` reads the reactor concurrently is the oracle race detector over the polling loop
   (HEAD fails the same pattern with `AX_UNSAFE_INTERP_UB`). Not weakened.
10. **Spec / scope.** SPEC-30 data-race freedom (no benign-race exception), SPEC-34 fairness rule recorded as the one-sentence
    decision in the report for the architect. No new diagnostics, no `BOOTSTRAP-SHORTCUT`.

### Findings

None blocking.

Notes (not FAILs):
- N1: orphan-table overflow silently drops the oldest orphan completion (a hang if that were a genuine one). Unreachable in
  practice (needs >256 unclaimed strays in one submit/register window) but the architect may want a debug counter or an
  explicit sentence in SPEC-35.
- N2: in `taskgroup_async_io.ax` and `timers_io_poll.ax` the `observed`/`polled` flags are set by tautologies
  (`a <= 64 && (p || !p)`); they prove the read happened, and the race detector is the actual check. Cosmetic.
- N3 (from the report, forwarded): `TimerWheel.is_empty()/active_count()` in `std/async/timer.ax` still read `active`
  without the wheel lock; the reactor duplicates the lock helpers (`timer_wheel_lock/unlock`) as a workaround. Follow-up task
  against `timer.ax`. Also the typeck `AX_TYPE_UNREACHABLE` false positive after `match fut.await { Ok(s) => return ..., Err(_) => {} }`
  in an `async fn` loop needs an architect-filed typeck task.
- N4 (harness, from the report): `taskctl snapshot` copies only files under `paths:`; `executor.ax`, `reactor.ax` and the conformance
  test are under `locks:` only, so a fresh `taskctl snapshot T428e` may drop them. The accept change set is correct
  (`taskctl changes` lists them); the orchestrator should keep the current snapshot content when gating or accepting.
  I did not refresh the snapshot: my three new tests were copied into it by hand (they sit under the task's `paths:`).

### Tests added (main tree)

Own run: all PASS interp/native/native-O1; native proof by the mutation above.

## Files changed
- tests/std/async/executor_reactor_mt/qa_spin_timer.ax
- tests/std/async/executor_reactor_mt/qa_udp_pingpong.ax
- tests/std/async/executor_reactor_mt/qa_block_on_spin.ax

## Follow-ups
- Architect: fold the fairness sentence into SPEC-34 (report); file `timer.ax` locked `is_empty`/`active_count` task (N3); file the typeck `AX_TYPE_UNREACHABLE` false-positive task; optionally submit-after-register order in `std/net/mod.ax` / `std/io/async_io.ax` (removes the window the orphan table covers).

VERDICT: PASS round=0
