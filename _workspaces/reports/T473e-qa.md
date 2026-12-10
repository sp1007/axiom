# T473e QA report

## Round 0

Gate scope: tooling-only task (`tools/axtest.py`, `tools/taskgate.py` and their self-tests). Worked only in `build-snap-T473e`.
The snapshot has no `build/` of its own and no compiler is under test, so the real runs used the main tree's
`build/axiomc2.exe` (`--compiler ../build/axiomc2.exe --build-dir ../build`). The change set cannot affect the compiler.
HEAD comparisons used `git archive HEAD tools` extracted to the scratchpad (`--root` pointing at the snapshot).

### Change set
`taskctl.py changes T473e`: stages `_workspaces/reports/T473e-report.md`, `tools/axtest.py`, `tools/taskgate.py`,
`tools/tests/axtest/test_axtest.py`, `tools/tests/taskgate/test_taskgate.py`. No `REFUSED` line. The four tool files in
the snapshot are byte-identical (`cmp`) to the main tree. Diff read in full: `Progress` class wraps `run_plan` only
when `--progress` is set; longest-first order, cache path, JSON and exit codes are untouched. taskgate adds
`run_streaming`, `planned_set`, `fmt_duration`, the `planned` JSON key, one markdown line and the hidden `--heartbeat-s`.

### Checks and evidence
| Check | Command (inside the snapshot) | Result |
|---|---|---|
| taskgate self-tests | `python tools/tests/taskgate/run_selftests.py` | 54 tests OK |
| axtest self-tests | `python tools/tests/axtest/run_selftests.py` | 147 tests OK |
| gatecheck self-tests | `python tools/tests/gatecheck/run_selftests.py` | 39 tests OK |
| harness selftest | `python .claude/skills/axiom-tasks/scripts/selftest.py` | 154/154 on the clean rerun; see Note 1 |
| archcheck | `python tools/archcheck.py` | 270 files, 0 violations |
| `--filter tools` | `axtest.py --filter tools -j 2` | TOTAL 21 PASS 21 |

Note 1 (snapshot artefact, not a task defect): the first two runs gave 153/154, failing only `A4-12 per-task timeout_min
400: T009 at 390 min`. `selftest.py` copies `tools/gen_selfhost_bundles.py` with `copy2` into its throw-away repo. The
snapshot copy had a fresh mtime (2026-12-10 15:00, from snapshot creation), so the overdue check saw activity under
`tools/` and answered `keep` instead of `probe`. The main-tree file is dated 2026-12-04. After
`touch -d "2026-12-04 21:09:13" tools/gen_selfhost_bundles.py` in the snapshot only, the rerun gave 154/154. The
task does not touch that file or `overdue.py`. Follow-up for the architect: this check depends on the mtime of a
file that `taskctl snapshot` copies, so it fails in any snapshot younger than 3 hours.

**Byte-identity without `--progress`** (HEAD `tools/axtest.py` against the snapshot's, `--no-cache -j 2 --exclude-requires axiom0-internal`):
- `run/basic`: 47 results, stdout and stderr `cmp`-identical, rc 0.
- `ui/intrinsics`: 2 results, stdout and stderr `cmp`-identical, rc 0.
- With `--progress` on `run/basic`: stdout `cmp`-identical to the run without it. stderr gains exactly 17 `[k/17] PASS id (secs)` lines
  (`[1/17] PASS run/basic/t117_width_exact.ax (0.2s)` ...). Every other stderr line is identical.
- The self-test `test_progress_lines_on_stderr_leave_stdout_unchanged` also covers text and JSON mode with PASS/FAIL/SKIP/XFAIL.

**taskgate output compatibility** (`--changed @<tools/tests/taskgate/test_taskgate.py>`, `--no-cache`, same command with the HEAD and snapshot `taskgate.py`):
- Exit codes are both 0. The JSON key sets differ only by `planned`.
  Every other key equals HEAD except timings (`wall_s`, `archcheck.s`, `smoke_check.estimate_s`, which varies by run; `axtest`, `cache`, `tools` were not compared).
- The markdown diff is only the new `- planned: ...` line, plus wall-time and self-test-duration numbers.
- The failure path is also unchanged. A run with a nonexistent compiler gives rc 1 for HEAD and snapshot, and the markdown
  differs only in per-test timings.
  Neither version changes how `fullrun.py` or the autopilot read the report (the `TASKGATE <id> exit=N` last line and the JSON keys are intact).

**Real end-to-end run** (36-id gate, `--heartbeat-s 0.25`, real `axiomc2.exe`, exit 0). stderr, in order:
```
taskgate T473e: planned: 36 ids (own 0, affected 0, smoke 36; deduplicated), 1 under selfhost/; ETA <= 24s at -j 2
still running: link/objdump_validate.test build_native/stress_4096_jumps.ax   (repeated heartbeat lines)
[1/36] ... through [36/36] PASS lir/neg.test (0.0s)
CACHED 0 HITS 0 MISS 24 ... / BASELINE OK / TOTAL 57 PASS 57 FAIL 0 SKIP 0 XFAIL 0
```
There are 36 `[k/N]` lines, one per id, in completion order. `still running:` names the ids in flight. stdout holds
the markdown only (`- planned: ...`, last line `TASKGATE T473e exit=0`), and the JSON has `planned` with `eta_s` 24.1 and 36 ids with history.
The self-test with a stub 6 s test and `--heartbeat-s 0.6` also covers the heartbeat.

**Mutation check.** In the snapshot only, I replaced the `Progress.done` write with `pass`. `tools/tests/axtest/run_selftests.py OutputTests` then gave
`FAIL test_progress_lines_on_stderr_leave_stdout_unchanged` and `ERROR test_progress_heartbeat_names_the_ids_in_flight`.
`TaskgateTests.test_live_progress_planned_line_and_per_test_lines` gave `AssertionError: 0 != 10`. The file was restored (`cmp` with
the backup and with the main-tree file) and no mutation remains in the snapshot.

**Native-evidence (step 4a):** the task adds no Axiom run/diff tests and changes no compiler path, so the rule does not apply.
**Spec/scope:** no compiler, `diag/codes`, or shared file other than the task's own `paths:` was edited. `docs/` was not touched.

### Findings
None blocking.

### Notes / follow-ups (non-blocking)
1. The ETA is printed as `ETA <= X` and documented as an upper bound, but in the real run above the gate took 54 s of axtest
   against `<= 24s`: it is computed from unloaded history and excludes the selfhost bundle regeneration, so on a loaded
   machine it is an optimistic estimate rather than a bound. Consider wording it `ETA ~` or adding the regen time.
2. Silent windows that remain: bundle regeneration before the first test, and the cache-mismatch re-run path (both
   already listed in the report).
3. The gate was not run with the main tree's `build/axiomc2.exe` rebuilt for the snapshot (no snapshot build exists). This is
   immaterial for a tooling-only change.
4. Adversarial checks were run by hand (failing-compiler parity against HEAD, byte-identity, mutation). I added no new
   permanent test files, so `## Files changed` below is empty.

### Files changed
(none)

VERDICT: PASS round=0
