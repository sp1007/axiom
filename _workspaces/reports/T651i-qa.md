# T651i QA — E16.9 — Test suite, task gate and task cycle work on Ubuntu (milestone M2)

## Round 0

Reviewer: `axiom-architect` (acting as QA gate for QA-owned task T651i).
Snapshot: `build-snap-T651i/` (refreshed against HEAD `ff99b3ec0692` + T651i's 7 changed files; bundles regenerated).

### Checks performed

1. **Change-set & harness audit:**
   - `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T651i` -> 0 `REFUSED` lines; stages `.claude/agents/axiom-qa.md`, `_workspaces/reports/T651i-report.md`, `tests/README.md`, `tests/windows-only.list`, `tools/axtest.py`, `tools/taskgate.py`, `tools/tests/axtest/test_axtest.py`.
   - `python .claude/skills/axiom-tasks/scripts/harness_check.py` -> `HARNESS OK` (exit 0; 1 pre-existing warning for optional `guard.py` hook).
   - `python build-snap-T651i/tools/archcheck.py --root build-snap-T651i` -> `archcheck: 292 files scanned, 0 violations` (exit 0).
   - `build_axiomc.py --stage 3 --cache-dir "../_workspaces/artifacts/compiler-cache"` inside `build-snap-T651i/` -> warning-free, `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`, `BUILD-AXIOMC OK` (exit 0).

2. **`tests/windows-only.list` & Ubuntu/WSL live verification:**
   - Audited all 1,075 entries in `build-snap-T651i/tests/windows-only.list`: 0 malformed lines, 0 duplicates, 0 wildcards. Every entry is an exact test ID or exact `<id> [[]<mode>]` pattern with an explicit reason (citing `T651j` for threads/futex/`thread_local` and `T651k` for fibers, or a concrete platform/toolchain reason / proposed follow-up).
   - `tests/smoke.list` has 77 entries: 70 run on Linux and 7 are legitimately listed in `tests/windows-only.list`.
   - Confirmed the 54 real Linux failures documented in `_workspaces/reports/T651i-report.md` are **not** silently hidden in `tests/windows-only.list`.
   - Live check on Ubuntu-26.04 via `wsl.exe -d Ubuntu-26.04 --exec python3 "/mnt/d/projects/compiler/new lang/build-snap-T651i/tools/axtest.py" --root "/mnt/d/projects/compiler/new lang/build-snap-T651i" --compiler /home/sp/t651i/build/axiomc2 --build-dir /home/sp/t651i/build -j 2 --exclude-requires axiom0-internal --verbose conformance/p11/e11_3_threads_sync/arc_mutex_8thread_stress.ax std/path/paths_windows.test`:
     - `conformance/p11/e11_3_threads_sync/arc_mutex_8thread_stress.ax [interp]` -> `PASS`
     - `conformance/p11/e11_3_threads_sync/arc_mutex_8thread_stress.ax [native]` & `[native-O1]` -> `SKIP ... windows-only: no threads, futex or thread_local on x86_64-linux yet (T651j)`
     - `std/path/paths_windows.test` -> `SKIP ... windows-only: tests Windows path semantics and drive letters`
     - Printed `WINDOWS-ONLY skipped 3 (patterns 1075)` immediately before `TOTAL 4 PASS 1 FAIL 0 SKIP 3 XFAIL 0` (exit 0).
   - Verified `_workspaces/artifacts/T651i/accept-sample.log` confirming the Ubuntu scratch-clone task cycle (`T999` in `~/t651i-cycle`: `snapshot` 47 generators / 163 files, `accept` commit `0f42edba`, `accept rc 0`).

3. **Unit & self-tests on both Windows and Ubuntu/WSL:**
   - Windows: `python build-snap-T651i/tools/tests/axtest/run_selftests.py` -> `SELFTEST 177 tests, 0 failures, 0 errors` (300.0s, exit 0).
   - Ubuntu/WSL:
     - `wsl.exe -d Ubuntu-26.04 --exec python3 "/mnt/d/projects/compiler/new lang/build-snap-T651i/tools/tests/axtest/test_axtest.py" -v OutputTests.test_windows_only_list` -> `OK` (2.118s, exit 0).
     - `wsl.exe -d Ubuntu-26.04 --exec python3 "/mnt/d/projects/compiler/new lang/build-snap-T651i/tools/tests/axtest/test_axtest.py"` -> `Ran 78 tests in 106.704s — OK (skipped=1)` (exit 0).

4. **Cross-platform gate rule & docs:**
   - `.claude/agents/axiom-qa.md` adds `### Gate on Ubuntu (T651i, ADR-0068)` covering Ubuntu gate invocation, `tests/windows-only.list` discipline, cross-building Windows smoke programs (`--target x86_64-windows`), and retaining periodic Windows full runs for `compiler/link`, `std/sys/windows`, and PE-path tasks.
   - `tests/README.md` documents the non-Windows host workflow and `tests/windows-only.list` format.

5. **Windows taskgate run (inside `build-snap-T651i/`):**

Command: `python tools/taskgate.py --task T651i --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --json-out _workspaces/artifacts/taskgate-T651i.json` -> `TASKGATE T651i exit=0`.

### taskgate T651i (`tools/taskgate.py`), compiler `D:/projects/compiler/new lang/build-snap-T651i/build/axiomc2.exe`

- root `D:/projects/compiler/new lang/build-snap-T651i`, HEAD `ff99b3ec0692`, compiler `D:/projects/compiler/new lang/build-snap-T651i/build/axiomc2.exe`, `-j 2` (explicit upper bound)
- memory budget 5.4 GB (0.8 x 6.8 GB available at start); peak reserved 0.1 GB, max 2 tests in flight, 0 oversize test(s) ran alone
- change set: 7 file(s) (working tree of build-snap-T651i vs HEAD)
  - `.claude/agents/axiom-qa.md`
  - `_workspaces/reports/T651i-report.md`
  - `tests/README.md`
  - `tests/windows-only.list`
  - `tools/axtest.py`
  - `tools/taskgate.py`
  - `tools/tests/axtest/test_axtest.py`
- planned: 56 ids (own 0, affected 19, smoke 37; deduplicated), 1 under selfhost/; ETA <= 1m45s at -j 2
- wall time: 624.8 s (axtest 103.4 s)

| part | ids | results | PASS | FAIL | SKIP | XFAIL | CACHED |
|---|---|---|---|---|---|---|---|
| own | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| affected | 19 | 19 | 19 | 0 | 0 | 0 | 0 |
| smoke | 37 | 58 | 58 | 0 | 0 | 0 | 0 |
| **total (dedup)** | 56 | 77 | 77 | 0 | 0 | 0 | 0 |

Cache: CACHED 0, miss 44, uncacheable 12, stored 44, dep_source exact, verification sample seed=None n=0 of 0 hits, mismatch none, rejected {}, producer snapshot
WEAK-NATIVE: 1 in the run; 0 in the task's own/changed tests
Baseline (`D:\projects\compiler\new lang\build-snap-T651i\_workspaces\baseline-failures.txt`): BASELINE OK
Failing ids: none
Tool self-tests: `tools/tests/axtest` PASS (SELFTEST 177 tests, 0 failures, 0 errors, 250.4 s); `tools/tests/gatecheck` PASS (SELFTEST 39 tests, 0 failures, 0 errors, 42.6 s); `tools/tests/hostenv` PASS (SELFTEST 29 tests, 0 failures, 0 errors, 37.3 s); `tools/tests/memgate` PASS (SELFTEST 65 tests, 0 failures, 0 errors, 11.3 s); `tools/tests/memsched` PASS (SELFTEST 46 tests, 0 failures, 0 errors, 17.8 s); `tools/tests/taskgate` PASS (SELFTEST 57 tests, 0 failures, 0 errors, 138.9 s)
archcheck: clean (exit 0) archcheck: 292 files scanned, 0 violations
smoke-check (tests/smoke.list): OK; est. worst-case draw 96 s
memgate: not run (the change set touches neither compiler/ nor std/)
axtest: `TOTAL 77 PASS 77 FAIL 0 SKIP 0 XFAIL 0` (exit 0)

### Findings
None.

### Follow-ups
After T651i lands, `axiom-architect` should file follow-up tasks for the 54 real Linux failures documented (and kept visible) in `_workspaces/reports/T651i-report.md`:
1. `AX_IO_WRITE_FAILED` writing `/tmp/axtest-.../*_O0` (~22 tests under `conformance/p12/e12_1_integers/` and `std/num/`).
2. Linux driver/compiler crashes & native mismatches (4 tests: `ui/copy_generic/drop_glue_need_low_memory_err.test`, `ui/instance_move_check/default_body_twice_low_memory_err.test`, `ui/linux_target/linux_target.test`, `run/mem_report/process_memory.ax`).
3. Undefined symbol `__ax_unwind_report` on Linux abort path (3 tests under `run/panic_message/`).
4. Internal COFF/compiler-driver tests & stage-1 stub (12 tests) and Windows path/scaling/misc tests (13 tests), plus adding `--target x86_64-windows` to Windows-artifact-only tests currently listed in `tests/windows-only.list`.

### Files changed
(none)

VERDICT: PASS round=0
