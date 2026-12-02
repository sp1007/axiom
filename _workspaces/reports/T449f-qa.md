# T449f QA

## Round 0

Scope: snapshot `build-snap-T449f/` (HEAD 450e97ca + `tools/affected_map.txt`). For the timing re-run I reused the
stage-2 compiler `build-snap-T311/build/axiomc2.exe` (the change is tool-only; no snapshot build needed).

Checks
- `taskctl.py changes T449f`: stages `_workspaces/reports/T449f-report.md` and `tools/affected_map.txt`; no REFUSED
  line. The "ignored line" note is the `STATUS:` line in the report, which is expected.
- Diff vs HEAD is exactly one line: the `compiler/interp` row. `e11_4_async` and `e11_5_executors` became
  `tests/conformance/p11`, and `tests/run/unsafe` was added. No other row changed, so nothing else was broadened.
  `tests/conformance/p13` is untracked at HEAD (`ls` in the snapshot fails), so leaving it out is correct under the
  file-header rule.
- The snapshot copy of `tools/affected_map.txt` is identical to the main-tree copy.
- `python tools/axtest_affected.py --check-map` in the snapshot prints `MAP-CHECK OK`, exit 0.
- `python tools/axtest.py --affected compiler/interp/x.ax --list`, exit 0, 383 SELECT entries. It selects all six
  `conformance/p11` epics (e11_1 14, e11_2 14, e11_3 10, e11_4 18, e11_5 10, e11_6 13) and `run/unsafe` in full
  (`oracle_ub` 58, `oracle_ub_alias` 30, `oracle_ub_compiler_sites` 4, `addr_native` 11).
  `SELECT conformance/p11/e11_2_atomics/litmus_atomic_ptr_tagged_epoch.ax <- ... map compiler/interp ->
  tests/conformance/p11` appears with the `[interp] [native] [native-O1]` legs.
- Wall time. I re-ran `--filter run/unsafe -j 2 --no-cache`: 183 cases, 183 PASS, 0 FAIL, 48 s, WEAK-NATIVE 0. This
  matches the engineer's 41 s. The engineer measured `conformance/p11` at 192 s with 1 FAIL, the known
  `litmus_atomic_ptr_tagged_epoch.ax [interp]` failure that T311's pending change fixes, so it is not a T449f finding.
  The added targets total about 4 minutes at `-j 2`, far under the ~30 min limit, so keeping the full
  `tests/run/unsafe` is correct.

Findings: none.

VERDICT: PASS round=0
