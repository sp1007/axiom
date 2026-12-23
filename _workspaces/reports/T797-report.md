# T797 — deterministic memsched self-test for an old runner sharing the cache dir

## Change
`tools/tests/memsched/test_memsched_qa.py`, `test_pre_t780_runner_sharing_the_cache_dir_keeps_peaks` (and the module docstring):

- The old runner is `axtest.py`, `axtest_cache.py` and `axtest_affected.py` of the fixed commit `c0aec7e2` (parent of the
  T780 commit), no longer `HEAD`. No module of the current tools is copied next to it. A guard asserts that none of the
  three files mentions `peaks.json`.
- `peaks.json` is replaced by fixed bytes (including an id that is not in the tree) before the old runner runs, and is
  compared byte for byte afterwards. No tolerance and no comparison between two measurements.
- `durations.json` is planted with a sentinel duration before the old runner runs; the test asserts that the old runner
  rewrote every entry, then that the new runner reads the rewritten file (`(recorded)`).

No other test in `tools/tests/memsched` takes `HEAD:` as the old version (`test_memsched.py` uses no git).

## Decisions
- Fixed commit rather than a written fixture: the test then exercises the real old runner. A shallow clone lacks the
  commit, and the test skips as it did before when `git show` failed. This repository is not shallow, and the CI
  workflow runs only `tools/tests/test_ci_hosted.py` among the tool self-tests.

## Evidence
- `run_selftests.py` in `build-snap-T797`, 10 runs in a row: each `SELFTEST 46 tests, 0 failures, 0 errors`, while other
  agents' `axiomc2.exe` / `axiomc_A.exe` compiles were running (checked with `tasklist`).
- Mutation proof (old runner patched in memory by a scratch driver, no repository file changed), all killed: deletes
  `peaks.json`; rewrites it with other data; rewrites it with the same data in another format; never writes
  `durations.json`; old runner taken from `HEAD` (stopped by the pre-T780 guard).

## Files changed
- tools/tests/memsched/test_memsched_qa.py
- _workspaces/reports/T797-report.md

## Task gate (run by the engineer)
`tools/taskgate.py --task T797 ... -j 2` in `build-snap-T797` (HEAD `bdf449b4` + this change; `axiomc2.exe` built there,
stage-2 == stage-3): exit 0. Smoke 38 ids, 61 results, 61 PASS; `tools/tests/memsched` self-tests 46/46; archcheck clean;
BASELINE OK; WEAK-NATIVE 0 in the task's own tests. memgate not run (no `compiler/` or `std/` change).

STATUS: COMPLETE round=0
