# T473e report — live progress for `taskgate`

## What was done
- `tools/axtest.py`: new flag `--progress` (default off) writes one line per completed test id to **stderr**,
  `[k/N] STATE id (secs)`, in completion order, and a heartbeat `still running: <ids in flight, oldest first>` after
  300 s without a completion (hidden `--heartbeat-s S` sets the interval, for self-tests). STATE is the worst state
  of the id's results (CRASH, TIMEOUT, XPASS, FAIL, else XFAIL, SKIP, PASS). Implemented as a `Progress` class that
  wraps `run_plan`; the longest-first order, cache handling, JSON, text output and exit codes are untouched.
- `tools/taskgate.py`: prints `taskgate <ID>: planned: N ids (own a, affected b, smoke c; deduplicated), K under
  selfhost/; ETA <= X at -j J` to stderr before the axtest run (ETA is an upper bound `max(sum/jobs, longest id)`
  from the axtest duration store; `unknown` without history; `(history for h of N ids)` when partial). It passes
  `--progress` to axtest and forwards the child's stderr line by line while it runs (`run_streaming`; stdout is read
  on a thread; the captured copy is still used for the report). New JSON key `planned` and one markdown line
  `- planned: ...`; everything else and the exit codes are unchanged. Hidden `--heartbeat-s` is passed through.
- Ordering decision of the triage kept: no "selfhost last" reordering.

## Evidence
- `python tools/tests/taskgate/run_selftests.py`: 54 tests OK (3 new: live progress + planned line + unchanged JSON
  keys, heartbeat with a 6 s stub test and `--heartbeat-s 0.6`, `planned_set` pure function).
- `python tools/tests/axtest/run_selftests.py`: 147 tests OK (2 new: `--progress` leaves stdout byte-identical in text and
  JSON mode and emits exactly `[k/N]` lines for PASS/FAIL/SKIP/XFAIL; heartbeat names the in-flight id, none without
  `--progress`).
- `python tools/tests/gatecheck/run_selftests.py`: 39 OK. `python .claude/skills/axiom-tasks/scripts/selftest.py`:
  154/154 checks. `python tools/archcheck.py`: 270 files, 0 violations.
- `python tools/axtest.py --filter tools -j 2 --compiler build/axiomc2.exe --exclude-requires axiom0-internal`:
  TOTAL 21 PASS 21.
- `axtest.py -j 2 run/basic --no-cache` (47 results): stdout and stderr of the HEAD version of `tools/` (git archive of
  HEAD) and of the working tree are byte-identical (`cmp`); with `--progress` stdout is identical and stderr gains
  only the 17 `[k/17]` lines.
- Real small run: `taskgate.py --task T473e --changed @<1 file> --compiler build/axiomc2.exe --build-dir build
  --exclude-requires axiom0-internal -j 2`: exit 0, stderr showed the planned line first, then `bundles regen: ...`,
  then `[1/37] PASS ...` through `[37/37] ...` as tests completed, then the cache/baseline/TOTAL lines; markdown on
  stdout has `- planned: 37 ids (own 0, affected 2, smoke 35; deduplicated), 1 under selfhost/; ETA <= 16s at -j 2`
  and `TASKGATE T473e exit=0`; `axtest: TOTAL 62 PASS 62`. (The 16 s ETA is far below the real 101 s because the
  machine was loaded by another gate and the history was recorded unloaded; it is documented as an upper bound of an
  unloaded run.)

## Notes / follow-ups
- The silent window that remains is the selfhost bundle regeneration inside axtest before the first test (40 s here);
  it prints its own summary line afterwards and is not covered by `--progress` (out of scope).
- In the mismatch re-run path (cache S6) no progress lines are written.

## Files changed
- tools/axtest.py
- tools/taskgate.py
- tools/tests/axtest/test_axtest.py
- tools/tests/taskgate/test_taskgate.py

STATUS: COMPLETE round=0
