# T651s QA

## Round 0

Gate run by T651s-qa (reviewer axiom-architect) on Linux, in snapshot
`build-snap-T651s` (HEAD 63000e2 + change set), compiler
`~/workspace/axiom/build/axiomc2`, `-j 2`, sequential. Report last line
`STATUS: COMPLETE round=0`; `taskctl.py changes T651s` exit 0, no REFUSED
(7 impl files + report; 9 changed after the QA test below was added and the
snapshot refreshed).

### Classification check (14 ids)
- (a) windows-only, 2 ids: the two new `tests/windows-only.list` entries are
  mode-scoped to `selfhost/interp/qa_interp_all.ax [native]` and
  `[native-O1]` only, reason `@link("kernel32")` unsupported on
  x86_64-linux, lifting task T659 — same shape as the T651r selfhost
  entries, no wider than the reason. Verified live: with `build/` deleted,
  `qa_interp_all` + the comptime probe ran TOTAL 6 PASS 4 FAIL 0 SKIP 2,
  the interp leg of qa_interp_all PASS and both native legs SKIP with the
  stated reason.
- (c) async-io, 9 ids: root cause confirmed not an IOCP gap. The fix is one
  `(root / "build").mkdir(exist_ok=True)` in `tools/axtest.py` before tests
  run, with regression test `test_build_scratch_dir_is_created`. It creates
  only the git-ignored scratch directory tests already write fixtures into;
  it cannot mask a test failure (assertions, exit codes and stdout checks
  are untouched). With `build/` deleted, the e11_6_async_io group plus the
  four std/async ids and the three perf ids ran TOTAL 57 PASS 21 FAIL 0
  SKIP 36 (native legs skip under the older T651j threads reason), and the
  runner had recreated `build/`.
- (c) perf/memory, 3 ids: the three check scripts mirror their synthetic
  cap/baseline values into the T651r platform sections; `git diff` on
  `tests/perf/memory/baseline.json`, `tests/perf/memory/caps.json` and
  `_workspaces/baseline-failures.txt` is empty — no shipped cap or baseline
  number changed, no baseline entry admitted or widened. All three ids PASS
  above, deciding on Linux as on Windows.
- (b) none, as reported.

### Simulated gate
`build/` deleted first, change set `compiler/interp/value.ax`:
`python3 tools/taskgate.py --task T651s --changed @/tmp/t651s-qa-changed.txt
-j 2 --no-cache --compiler ~/workspace/axiom/build/axiomc2` — exit 0 in
3m24s; axtest TOTAL 1205 PASS 863 FAIL 0 SKIP 342, BASELINE OK, failing ids
none, archcheck clean (296 files, 0 violations), smoke-check OK, memgate
PASS (linux-x86_64, M2, all five workloads), WEAK-NATIVE 0 in the task's
own/changed tests, cache mismatch none. `build/` existed again afterwards,
recreated by the runner.

### Probe and mutations (snapshot only, restored byte-identical)
- `tests/run/comptime/qa_const_str_comptime_fn_arena.ax` PASS in interp,
  native and native-O1 (exact stdout, exit 42).
- Mutation 1: removing the `mkdir` line from snapshot `tools/axtest.py` and
  deleting `build/` makes `std/async/io/async_file_overlapped.ax [interp]`
  FAIL again (exit 1, TOTAL 3 PASS 0 FAIL 1 SKIP 2) — the fix is load-bearing
  and the regression class is live. Restored, `cmp` clean against main tree.
- Mutation 2: corrupting the probe's expected stdout makes all three modes
  FAIL (stdout differs at byte 14, TOTAL 3 PASS 0 FAIL 3) — native evidence
  is real, not exit-0-only. Restored, `cmp` clean.
- QA adversarial test added:
  `tests/run/comptime/qa_const_str_comptime_fn_arena_qa.ax` (second pick
  after sixteen churn evaluations, first pick printed last, exact stdout,
  exit 43) PASS in all three modes after snapshot refresh.

### Other checks
- Smoke: `axtest.py --smoke -j 2` TOTAL 60 PASS 55 FAIL 0 SKIP 5.
- archcheck: 296 files, 0 violations.
- axtest self-tests: 178 tests, 0 failures (1 skipped), including the new
  scratch-dir regression.
- `harness_check.py` HARNESS OK (exit 0); `reqcov.py --strict` COVERAGE OK
  (exit 0).
- Windows behaviour unchanged by construction (mkdir of an existing
  directory is a no-op, platform-section mirroring is unread by Windows
  memgate, windows-only entries apply only off Windows); final proof is
  both CI jobs after push, as the acceptance states.

### Findings
None. Notes: the older native async windows-only block still cites T651j
(done) — already recorded as a follow-up in the impl report, not this task.

## Files changed
- tests/run/comptime/qa_const_str_comptime_fn_arena_qa.ax

VERDICT: PASS round=0
