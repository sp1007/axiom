# T426a report - reactor tests deterministic under load

## Root cause

1. Shared fixed scratch file (the failure seen in the repro). `iocp_completion_wakeup.ax` used
   `build/t426_iocp_test.bin` and `qa_reactor_timer_edge_cases.ax` used `build/t426_qa_edge.bin`.
   `axtest.py` runs the variants interp, native and native-O1 on parallel workers (`-j 2`) with the same cwd
   (the repo root), and several runner invocations can run the same ids. The variants opened (CREATE_ALWAYS /
   truncate), re-opened and `remove()`d one another's file. Symptoms: `iocp_completion_wakeup` exit 5
   (`ERR open_read`, "interp/native disagree: interp exit 0, native exit 5"), and the 4th result flag
   (`file_offset_ok`) of `qa_reactor_timer_edge_cases` printing 0 (stdout differs at byte 37).
2. Wall-clock race in the timer test (latent, not hit in the repro runs). Section 1 spawned 10 tasks that
   `sleep_until(now + 500 ms)` and assumed all 10 registered before the deadline. `SleepFuture.poll` returns
   Ready at once for an expired deadline instead of registering, so a stall longer than the lead would let late
   tasks log first and break the FIFO order.
3. A fixed iteration cap in section 5 (64 turns of 5 ms = about 320 ms to see the cancellation completion).
   This is also a load-sensitive bound.

No library or reactor change is needed: both causes are in the tests.

## Failing run before the fix

Repro driver (not in the repo; scratchpad): 4 busy Python loops plus 2 concurrent
`python tools/axtest.py --compiler build/axiomc2.exe --no-cache -j 2 iocp_completion_wakeup qa_reactor_timer_edge_cases`
invocations, 5 rounds (10 invocations). Result: 5 of 10 invocations failed, for example

- `iocp_completion_wakeup.ax [native]` / `[native-O1]`: interp/native disagree, native exit 5
- `qa_reactor_timer_edge_cases.ax [interp]`: stdout differs at byte 37 (the `file_offset_ok` flag)

Both tests passed when run alone (6/6, about 7 s).

## Fix (tests only, assertions unchanged)

- `tests/std/async/reactor/iocp_completion_wakeup.ax`
  - `make_unique_path()` builds `build/t426_iocp_<16 hex>.bin`; the digits are the monotonic clock mixed with
    the address of the path buffer. The file is removed at the end and on every early-return path after it was
    created (and its handle closed first), and the path buffer is freed.
  - The unused `address_of` intrinsic was dropped.
- `tests/std/async/reactor/qa_reactor_timer_edge_cases.ax`
  - Same unique-path scheme (`build/t426_qa_edge_<16 hex>.bin`). The `remove` now also runs when an earlier step
    failed.
  - The tie-breaking scenario is the helper `run_tie_scenario(exec, lead_ns)`. It uses the setup-verification
    pattern of `timer_wheel_100_timers.ax`: after spawning, `try_tick()` is driven until the ready queue is empty,
    and the test checks that `active_count() == 10` and that no timer has fired. A disturbed setup is run to
    completion, discarded, and repeated with the lead doubled (500 ms, 1, 2, 4, 8 s). The FIFO check still
    covers all 10 ids and `tie_ok` still needs `setup_ok`, so a run can never pass on an unchecked setup.
  - Section 5: the abandoned-accept drain loops are capped at 2000 turns (about 10 s) instead of 64. They exit
    as soon as `in_flight_count()` is 0, so the bound only guards against a hang.
  - Every other observable check is unchanged: cancellation counts, `next_deadline_ns`, interval clamp and
    `reset`, offset-7 read, zombie reclamation (`reclaimed == 2`). The expected stdout lines are unchanged.
- Short real sleeps in section 3 (`sleep_ns(500 us / 2 ms)`) only feed "at or after" style checks (`new_next >
  old_next`), so they need no change.

## Verification (compiler `build/axiomc2.exe`, `--no-cache`)

Note: `build/axiom0.exe` in the main tree predates the `std.asyn` module rename, so the runs used `axiomc2.exe`.

- Under load: 4 busy loops, 2 concurrent axtest invocations with `-j 2` of the two ids, 20 rounds = 40
  invocations x 6 variant results = 240 results: 40/40 invocations `TOTAL 6 PASS 6 FAIL 0`. The same driver produced
  5/10 failures before the fix.
- Alone: 3 more consecutive runs `TOTAL 6 PASS 6`; plus the whole `std/async/reactor` directory `TOTAL 24 PASS 24`.
- No `build/t426*` scratch file is left behind.
- Neither id was added to `_workspaces/baseline-failures.txt`.
- The `build-snap-T426a` snapshot gate (`tests/std/async` and the per-task gate suite) is left to QA. Only two
  test files changed, and `tests/std/async/reactor` passes in the main tree.

## Follow-ups

- Other std/async ids with the same root cause: not scanned beyond the reactor directory (24/24 pass under the
  runs above). A grep for other fixed `build/t426_*` names is a cheap QA check.
- `build/axiom0.exe` in the main tree is stale for `std.asyn.*` tests; use `--compiler build/axiomc2.exe` or a
  snapshot build.

## Files changed
- tests/std/async/reactor/iocp_completion_wakeup.ax
- tests/std/async/reactor/qa_reactor_timer_edge_cases.ax

STATUS: COMPLETE round=0
