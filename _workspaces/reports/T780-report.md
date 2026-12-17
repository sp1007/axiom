# T780 — E18.8 Memory-aware parallelism in axtest, taskgate and the self-build tools (round 0)

Owner requirement REQ-OWNER-012, ADR-0064 D6. Machine: 16 GB RAM, 8 logical CPUs, Windows 11; shared with a running
T577 gate and other agents, so free RAM during the work was 5-9 GB (state of the machine is quoted per number below).

## What was done
- `tools/bootstrap.py`: `available_physical_bytes()` (GlobalMemoryStatusEx; `/proc/meminfo` on Linux; override
  `AXIOM_AVAILABLE_RAM_MB`), `peak_rss_bytes()` (= max(PeakWorkingSetSize, PeakPagefileUsage), reuses
  `query_peak_memory_bytes`), and the heavy-stage guard `heavy_stage(key)` used by `run_stage_build` (every compile stage
  of the self-build): (1) asserts that no other heavy stage runs in the process (AssertionError, documented in the module
  docstrings of `bootstrap.py` and `build_axiomc.py`); (2) before the stage starts, if free RAM < last recorded peak of
  that stage + 10 % it logs `bootstrap: waiting for memory ...`, polls every 15 s for at most 10 min, then logs a WARNING
  and proceeds (never fails the build); (3) logs `bootstrap: heavy stage <key> starts (exclusive ...)`; the stage peak is
  recorded afterwards in `<main checkout>/_workspaces/artifacts/stage-peaks.json` (git-ignored; peaks < 256 MB, i.e. stub
  compilers of the self-tests, are not recorded).
- `tools/axtest.py`: peak RSS of every test (heaviest process of its entries, measured in `run_proc` through the Popen
  handle) -> `peaks.json` next to `durations.json` in the axtest cache dir (latest measurement wins); default
  `-j = max(1, min(cpus, 8, floor(0.7 x available RAM / 1 GB)))`; `MemScheduler` (strict start order = longest-first; a test
  starts when sum(reserved peaks of the running tests) + its own <= 0.8 x RAM available at start, unknown peak = 1 GB,
  cache hit = 0; an oversize test runs alone; explicit `-j N` remains an upper bound; used for the main pool and the
  S6 mismatch re-run). One stderr line `axtest: -j N (...) memory budget X GB (...)` (stderr, so stdout stays stable);
  `--progress` lines gain ` reserved <MB> MB (unknown|recorded|cached) peak <MB> MB`; `--json` gains `memory{}` and a
  per-result `peak_mb`. Filters accept the repo-relative form (`tests/run/numeric` == `run/numeric`).
- `tools/axtest_cache.py`: `load_peaks` / `save_peaks` (+ `save_durations(..., peaks)`).
- `tools/taskgate.py`: `-j` default = the axtest rule (explicit `-j` kept); the report (markdown + JSON) states the
  effective `-j`, its source and the memory budget / peak reserved.
- `tools/tests/memsched/` (new): 33 unit tests (formula, scheduler with synthetic peaks and fake RAM, durations/peaks store,
  heavy-stage guard incl. wait/timeout/concurrency assertion, end-to-end with the stub compiler).
- `tools/tests/axtest/test_axtest.py`: the progress-line regex accepts the new optional tail (needed because the format
  changed; `tools/tests/axtest` was added to the task's `paths:` for this one-line edit).

## Acceptance evidence
1. Unit tests: `python tools/tests/memsched/run_selftests.py` -> `SELFTEST 33 tests, 0 failures`. Covered: 8 GB free -> -j 5,
   2 GB -> 1, cpu cap and cap 8, unknown RAM; one 5 GB + 100 x 50 MB tests on 8 GB never exceed 6.4 GB; two 5 GB tests never
   overlap; a 7 GB test (> budget) runs alone; `-j 2` upper bound; FIFO start order; errors propagate.
2. Real run `python tools/axtest.py tests/run/numeric --compiler build/axiomc2.exe --progress --no-cache`
   (logs `_workspaces/artifacts/T780-numeric-run{1,2}.err/.txt`): `TOTAL 843 PASS 843 FAIL 0` both runs.
   Run 1: `axtest: -j 5 (default ...; available RAM 8.5 GB at start) memory budget 6.8 GB`, all 291 ids `reserved 1024 MB (unknown)`;
   `peaks.json` stored 291 ids. Run 2: `-j 6 (... 8.6 GB) memory budget 6.9 GB`, 291/291 ids `reserved <peak> MB (recorded)`,
   0 `(unknown)` (e.g. `[2/291] PASS run/numeric/intrinsic_ops.ax ... reserved 448 MB (recorded) peak 448 MB`).
3. `build_axiomc.py --stage 3 --opt both` in the snapshot `build-snap-T780` (log `_workspaces/artifacts/T780-build.log`):
   `FIXED-POINT (O1) OK` (2dda77155040ebc5...), `FIXED-POINT (O0) OK` (f2d83cdf85398f93...), `STAGE0-GUARD OK`,
   `BUILD-AXIOMC OK`, rc=0; seven `bootstrap: heavy stage ... starts (exclusive: ...)` lines, strictly one at a time, never a
   `waiting for memory` (free RAM was 7-8.9 GB at every stage start and no recorded peak existed yet; the first recorded peaks
   are now in `stage-peaks.json`, so the next self-build checks free RAM against them). Stage peaks (wall / WS / commit):
   axiom0->c1 255 s 3643 / 4010 MB; seed->A O1 468 s 5096 / 5144; B O1 480 s 5094 / 5144; C O1 469 s 4750 / 5144;
   seed->A O0 429 s 5406 / 5482; B O0 430 s 5413 / 5482; C O0 369 s 5412 / 5483 MB.
4. Regression: `tools/tests/axtest` 147/147, `tools/tests/taskgate` 54/54, `tools/tests/build_axiomc` 46/46,
   `.claude/skills/axiom-tasks/scripts/selftest.py` 154/154, `harness_check.py` HARNESS OK
   (after the final `peaks.json` change: memsched 33/33 and axtest `test_cache`+`OutputTests` 74/74 re-run).

## Table: default `-j` on this machine (8 logical CPUs, 16 GB total)
| Tool | Before | After (RAM free at start -> default `-j`) |
|---|---|---|
| `axtest.py` | 8 always | 8.6 GB -> 6; 8.5 GB -> 5; 6.9 GB -> 4; 5.3 GB -> 3; 2 GB -> 1 (measured during this task, T577 gate running) |
| `taskgate.py` | 2 always | same rule as axtest (8.6 GB -> 6); an explicit `-j 2` (the owner's QA rule) still gives 2 |

## Per-test peak RSS of the 5 heaviest ids measured (`tests/run/numeric`, axiomc2 -O1; `peaks.json`)
| id | peak RSS |
|---|---|
| run/numeric/intrinsic_ops.ax | 447.8 MB |
| run/numeric/mixed_int_matrix/shift_counts.ax | 284.1 MB |
| run/numeric/mixed_int_matrix/pairs_i8.ax | 224.8 MB |
| run/numeric/mixed_int_matrix/pairs_i16.ax | 223.5 MB |
| run/numeric/mixed_int_matrix/pairs_i32.ax | 222.1 MB |

The selfhost ids (about 5 GB each) were not run here (machine shared, one heavy job at a time); the self-build stages above
are the 5 GB data points, and the scheduler reserves 1 GB for such ids until their first run records the real peak.

## Notes and follow-ups for the architect/QA
- Changing `tools/axtest*.py` changes the runner hash of the cache key: the first run after this task is uncached once.
- A runner older than T780 (e.g. a snapshot taken earlier) rewrites `durations.json` from scratch; peaks therefore live in
  the separate `peaks.json` and survive that.
- taskgate's bare default `-j` can now exceed the former fixed 2 when RAM is plentiful (6 at 8.6 GB free). Callers that follow
  the owner rule "`-j 2` at most" must keep passing `-j 2`; the memory budget still applies on top. Architect may want to cap
  the taskgate default at 2.
- Peak measurement covers the processes the runner starts itself (compiler, program); grandchildren and non-Windows hosts are
  reported as unknown (0) and fall back to the 1 GB reserve. Scheduling is strict FIFO (no bypass), which avoids starving a
  heavy test at the cost of some idle slots behind it.
- `tests/run/numeric` in the acceptance text is accepted as a filter now (previously it matched nothing: ids start at `run/`).
- Gate hint: `tools/tests/memsched` has `run_selftests.py`; `tools/affected_map.txt` is not mine to edit — if taskgate does not
  derive `tools/tests/memsched` from the change set, add the row (`tools/axtest*.py`, `tools/bootstrap.py` -> memsched).
- `test_cleanup_of_temp_dirs` (axtest self-test) is racy when other agents run axtest concurrently (it failed once while the
  T577 gate ran, passed in the final 147/147 run); not related to this change.

## Files changed
- tools/axtest.py
- tools/axtest_cache.py
- tools/taskgate.py
- tools/bootstrap.py
- tools/build_axiomc.py
- tools/tests/axtest/test_axtest.py
- tools/tests/memsched/run_selftests.py
- tools/tests/memsched/test_memsched.py

STATUS: COMPLETE round=0

## Orchestrator note (before gate)

The default `-j` of `tools/taskgate.py` is capped at 2 (project rule, owner decision 2026-11-13: gates run at most `-j 2`; an explicit `-j N` still wins). `axtest.py` keeps the memory-aware default.

STATUS: COMPLETE round=0

## Fix round 1

QA gate round 0 (FAIL): `OutputTests.test_progress_lines_on_stderr_leave_stdout_unchanged` compared two runs whose stderr now contains the live free-RAM budget line. Fix (orchestrator): `run_axtest` in `tools/tests/axtest/test_axtest.py` pins `AXIOM_AVAILABLE_RAM_MB=8192` (setdefault, test-only; the production default is unchanged). The test passed 3/3 runs locally.

STATUS: COMPLETE round=1
