# T781 — E18.8 `tools/memgate.py`: memory baseline and ratchet (ADR-0064 D6, SPEC-76 AXS-MEM-003)

Owner: axiom-qa (implementer round 0). Snapshot: `build-snap-T781` (HEAD 05ce661a + 12 changed files).

## Summary

`tools/memgate.py` measures the memory corpus of ADR-0064 D2 and fails when a number regresses:

- **Corpus** (`tests/perf/memory/corpus.json`): B1 hello `-O0`/`-O1` (`tests/perf/memory/hello.ax`), B2 `examples/json_fmt`
  `-O1`, B3 `tests/run/numeric/intrinsic_ops.ax` `-O1`, B4 `tools/gen_large.py --lines 10000 --seed 1` `-O1` (generated
  into a temp dir at run time, never committed), all with `build -O<n> --mem-report` (T778), one at a time, `--runs 2`
  (default). B5 (`--corpus full`): parsed from a `build_axiomc.py`/`bootstrap.py` log (`--build-log`, repeatable):
  `b5_selfbuild_O1` = max RSS over the `SEED-A`/`STAGE2`/`STAGE3 (O1)` lines, `b5_axiom0_stage1` = the `STAGE1` line
  (axiom0 -> axiomc1, informational: only capped at 4.5 GB, ADR-0064 D2).
- **Numbers**: from the `mem: total` line: `arenas_bytes` (deterministic), `heap_peak_bytes` (when T779 prints
  `heap_peak=`; compared only once the baseline has it), `rss_mb` = `peak_rss` (max of working set and commit peak).
- **Verdict**: a workload FAILS when `arenas_bytes`/`heap_peak_bytes` > baseline x 1.02, `rss_mb` > baseline x 1.15, a number
  exceeds the cap of the active milestone (`tests/perf/memory/caps.json`: `active` = M0, M1/M2 = the ADR-0064 D2 values, plus
  an `always` cap of 4608 MB for axiom0 -> axiomc1), the baseline has no entry for it, or the compile failed / printed no
  `mem: total` / its deterministic numbers differ by more than 0.1 % between the repeated runs. Exit 0 pass, 1 fail,
  2 usage/environment error. Output: a Markdown table (`MEMGATE PASS|FAIL` last line) and `--json-out`.
- **`--update-baseline`** only lowers (deterministic numbers: any decrease; RSS: a decrease of more than 5 %, so
  noise does not ratchet the baseline to the luckiest run) and records numbers that had no baseline; a grown number stays
  and the comparison after the update still fails on it. Raising needs `--allow-raise ADR-NNNN` naming an existing
  `spec/decisions/ADR-NNNN-*.md`; every raise is logged in `baseline.json` `raised`.
- **Test hook** (not in the compiler): `--fake` / `MEMGATE_FAKE=1` replaces the measurements by the baseline numbers scaled by
  `MEMGATE_FAKE_DET_PCT` / `MEMGATE_FAKE_RSS_PCT`.
- **`tools/taskgate.py`**: step (6) runs `memgate --corpus small` after the test run (idle machine) whenever the change set
  touches `compiler/` or `std/`; verdict reason `memgate FAIL: <ids>`; a `memgate` record in the JSON and a section
  `memgate: PASS|FAIL (...)` + table in the Markdown. It prints `memgate: not run (<reason>)` when the change set touches
  neither, or the root has no `tests/perf/memory/{corpus,baseline}.json` (fixture repos of the taskgate self-tests,
  pre-T781 checkouts). A missing compiler is an exit-2 memgate error and fails the gate.
- **`fullrun.py`**: new `plan [--full]` (dry run: tier, commands, memgate step, records nothing) and
  `memgate --build-log <log> [--compiler PATH] [--root DIR]` (runs `--corpus full`, records `exit`/`failing`/`milestone` in the
  running sweep). `start` marks the sweep `memgate_required`; `finish --clean` is refused unless that sweep has a recorded
  memgate PASS (`--skip-memgate` overrides and is logged); sweeps started before this change and `finish` without
  `--clean` are unaffected.
- **`.claude/agents/axiom-qa.md`**: one paragraph in "Per-task gate scope": memgate PASS is part of every gate verdict;
  a task that lowers memory updates the baseline in its change set; Tier 1/2 run `fullrun.py memgate`.
- **`tools/affected_map.txt`**: `tests/run/mem_report` added to the `compiler/driver` row (T778 gate note);
  `axtest_affected.py --check-map` OK. The task file's `paths:` now lists `tools/affected_map.txt` (moved from `locks:`).

## Baseline (acceptance 1)

Recorded with the snapshot-built `axiomc2.exe` (`build_axiomc.py --out build --stage 2 --opt O1` in `build-snap-T781`: axiom0 ->
axiomc1, seeded A, B, C; sha256 prefix `3cbcd9d798004d42`, A == B == C), `tools/memgate.py --corpus full --runs 3
--update-baseline` (the B1-B4 compiles one at a time; the build stages ran with `-j 1` exclusive heavy stages). Machine: 8 logical
CPUs, 16 GB, Windows 11; free RAM 4.7-8.2 GB during the work; **another task's (T585) build and gate ran concurrently**, so
wall times are not meaningful, the RSS numbers are process peaks and agree with T778's table.
Raw: `_workspaces/T781/baseline_record.json`, `_workspaces/T781/build_axiomc_peaks.log` (the B5 lines).

| workload | arenas_bytes | arenas MiB | rss_mb |
|---|---|---|---|
| b1_hello_O0 | 262,375 | 0.25 | 11.5 |
| b1_hello_O1 | 261,935 | 0.25 | 11.7 |
| b2_json_fmt_O1 | 47,703,677 | 45.49 | 72.3 |
| b3_intrinsic_ops_O1 | 399,074,279 | 380.59 | 438.4 |
| b4_gen_large_O1 (9,986 lines) | 53,314,394 | 50.84 | 92.3 |
| b5_selfbuild_O1 (max of SEED-A/STAGE2/STAGE3) | - | - | 5162.1 (ws 5113.8, commit 5162.1) |
| b5_axiom0_stage1 (axiom0 -> axiomc1, informational) | - | - | 4014.4 (ws 2536.6, commit 4014.4) |

Re-measured from the snapshot root (different absolute paths): all five B1-B4 rows PASS at +0.0 %, RSS -0.1 % for json_fmt
(`_workspaces/T781/rerun_snapshot_root.json`), so the baseline does not depend on the checkout location.

## Mutation proof (acceptance 2)

`MEMGATE_FAKE_DET_PCT=<d> MEMGATE_FAKE_RSS_PCT=<r> python tools/memgate.py --corpus small --fake`:

| d | r | exit | verdict line |
|---|---|---|---|
| 0 | 0 | 0 | MEMGATE PASS (5 workload(s)) |
| +1 | 0 | 0 | MEMGATE PASS |
| +5 | 0 | 1 | MEMGATE FAIL (all 5 workloads) |
| 0 | +10 | 0 | MEMGATE PASS |
| 0 | +20 | 1 | MEMGATE FAIL (all 5 workloads) |

Also covered by unit tests (`FakeMode.test_mutation_proof_*`). Real-compiler mutation: the baseline `b3_intrinsic_ops_O1.arenas_bytes`
lowered by 5 % in a scratch copy -> `MEMGATE FAIL b3_intrinsic_ops_O1: arenas_bytes 399074279 > baseline 380070741 x 1.02 (+5.00 %)`,
exit 1. Through taskgate (snapshot only, restored afterwards): baseline `b2_json_fmt_O1` lowered by 5 % ->
`TASKGATE T781 exit=1 (memgate FAIL: b2_json_fmt_O1)` (`_workspaces/T781/taskgate_memgate_mutated.md`).

## taskgate / fullrun wiring (acceptance 3)

- `python tools/taskgate.py --task T781 --compiler build/axiomc2.exe --changed @<list with compiler/README.md and tools/memgate.py> ...`
  in the snapshot: `memgate: PASS (exit 0, 13.4 s, milestone M0)` + the 5-row table, `TASKGATE T781 exit=0`
  (`_workspaces/T781/taskgate_memgate.md`). Unit coverage: `tools/tests/memgate/test_integration.py` (trigger rule, not-run cases,
  pass/fail/error mapping, markdown).
- `python .claude/skills/axiom-tasks/scripts/fullrun.py plan` / `plan --full` lists step 4 `fullrun.py memgate --build-log <build-log>
  --compiler build/axiomc2.exe` (= `tools/memgate.py --corpus full`) and step 5 `finish --clean (refused unless step 4 recorded a PASS)`;
  state file untouched (checked by `FullrunWiring.test_plan_lists_memgate_and_records_nothing`).

## Tests and gate in the snapshot (acceptance 4)

- `python tools/tests/memgate/run_selftests.py`: `SELFTEST 54 tests, 0 failures, 0 errors` (tolerance boundaries, RSS/deterministic classes,
  cap selection M0/M1/M2 + `always`, ratchet-only update incl. 5 % RSS rule, `--allow-raise` ADR check, fake-mode mutation proof, stub-compiler
  end-to-end (regression, nondeterminism, compile failure, missing total line, missing compiler, full corpus with a build log), taskgate and
  fullrun wiring, shipped corpus/caps consistency).
- Full task gate: `python tools/taskgate.py --task T781 --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2
  --json-out _workspaces/artifacts/taskgate-T781.json` (snapshot, working-tree change set = 12 files): own 0 ids (no test directory in
  `paths:` other than the helper-only `tests/perf/memory`), affected 6, smoke 36 (34 groups), `axtest TOTAL 63 PASS 63 FAIL 0`, baseline OK,
  archcheck clean, smoke-check OK, WEAK-NATIVE 0. Tool self-tests: `tools/tests/memgate` 54 OK, `tools/tests/taskgate` 54 OK,
  `tools/tests/axtest` one failure `test_axtest.OutputTests.test_cleanup_of_temp_dirs` on that run (211 s, machine shared with T585's
  gate); that test lists the shared system TEMP before/after and fails when any other process creates an `axtest-*` directory in between,
  so a concurrent axtest of another agent breaks it. Re-run alone in the same snapshot: `SELFTEST 147 tests, 0 failures, 0 errors`.
  Pre-existing flakiness unrelated to this change (the test does not touch memgate or the affected map). Report: `_workspaces/T781/taskgate.md`.
- The affected set (derivation in the report): `tools/tests/axtest` and `tools/tests/taskgate` (their tests name `tools/affected_map.txt`),
  `tools/tests/memgate`; the four `tests/perf/memory` files are "unmatched" (nothing references them) which is correct.
- `harness_check.py`: HARNESS OK (only the optional guard-hook warning).

## Spec deviations / decisions

1. **Run-to-run determinism tolerance 0.1 %.** `--mem-report` arenas of `json_fmt` differed by 12-13 bytes of 47.7 MB between
   two runs of the same binary (`47703574` vs `47703587`, about 1 run in 3), so a bit-exact check would make the gate flaky.
   memgate takes the maximum of the runs and fails only when the runs differ by more than 0.1 %. Likely cause: variable-width text of the
   mem samples themselves; not investigated (T778 follow-up for the architect: make the counter exactly deterministic, which
   would let this tolerance go to 0).
2. **RSS source** is the compiler's own `mem: total ... peak_rss` (agrees with the external `PROCESS_MEMORY_COUNTERS`, T778 report), not a
   second external measurement; the minimum of the runs is compared.
3. **B5 numbers** have no arena counter (the build log has none); they are RSS only. `b5_axiom0_stage1` is baselined too (x 1.15) and capped at
   4608 MB in every milestone (ADR-0064 D2 "informational, <= 4.5 GB").
4. **`finish --clean` enforcement** is gated by `memgate_required` set by `start`, so a sweep already running when this lands is not
   blocked. No sweep is running now.
5. Caps are on RSS in MB (ADR D1 metric); the ADR's final budgets are RSS targets. `caps.json` `active` is flipped by the tasks that reach M1 (T784)
   and M2 (T790).
6. `memgate` is skipped (with a printed reason) when `tests/perf/memory/{corpus,baseline}.json` do not exist in the root, so taskgate fixtures
   and a root without the corpus keep working; once the baseline exists the gate cannot silently skip.

## Follow-ups noticed

- `--mem-report` arenas are not bit-deterministic (about 13 bytes; see decision 1).
- `tools/tests/axtest::test_cleanup_of_temp_dirs` is flaky when other agents run axtest at the same time (shared TEMP); suggest comparing only
  directories whose name embeds this process's pid/prefix, or listing a private `TMP`.
- Once T779 prints `heap_peak=`, run `python tools/memgate.py --corpus small --update-baseline` to record `heap_peak_bytes` (compared only after that).
- `build-snap-T781/build` contains the full seeded build (axiomc1/2/3, ~1.4 GB); QA may reuse it for the gate.

## Files changed
- tools/memgate.py
- tools/taskgate.py
- tools/affected_map.txt
- .claude/skills/axiom-tasks/scripts/fullrun.py
- .claude/agents/axiom-qa.md
- tests/perf/memory/corpus.json
- tests/perf/memory/caps.json
- tests/perf/memory/baseline.json
- tests/perf/memory/hello.ax
- tools/tests/memgate/run_selftests.py
- tools/tests/memgate/test_memgate.py
- tools/tests/memgate/test_integration.py
- _workspaces/T781/baseline_record.json
- _workspaces/T781/build_axiomc_peaks.log
- _workspaces/T781/rerun_snapshot_root.json
- _workspaces/T781/taskgate.md
- _workspaces/T781/taskgate_memgate.md
- _workspaces/T781/taskgate_memgate_mutated.md
- _workspaces/reports/T781-report.md

STATUS: COMPLETE round=0
