# T449d QA

## Round 0

Snapshot `build-snap-T449d` (HEAD 66b62cf4 + the task's change set), compiler `build/axiomc2.exe` built there. The main working tree was not built or tested.

### Change set
- `taskctl.py changes T449d` stages `tools/affected_map.txt`, `tools/axtest.py`, `tools/taskgate.py`, `tools/tests/taskgate/test_taskgate.py` and the report. The only non-stage line is "ignored line in Files changed: STATUS: COMPLETE" (the status marker). There is no REFUSED line.
- Ownership is correct: `tools/taskgate.py` and `tools/tests/taskgate` are in `paths:`; `tools/axtest.py` and `tools/affected_map.txt` are in `locks:`.

### Self-tests and map
- `tools/tests/taskgate/run_selftests.py`: `SELFTEST 47 tests, 0 failures, 0 errors`.
- `tools/tests/axtest/run_selftests.py`: `SELFTEST 145 tests, 0 failures, 0 errors`.
- `tools/axtest_affected.py --check-map`: `MAP-CHECK OK`.

### Independent demo (not the implementer's)
I added two scratch tests in the snapshot and removed them afterwards: `zz_qa_fail.ax` (200 padded lines of stdout, wrong exit) and `zz_qa_timeout.ax` (`timeout: 2`, infinite loop). Command: `taskgate --extra ... --json-out ... --no-cache -j 2`.
- Log shows `FAILED <id> [<mode>] <state> (<secs>s)`, then an indented `exit N; <message>` line, then the `    | ` tail.
- The JSON has a `failures` list. All other top-level keys are unchanged, so the change is additive.
- FAIL records, in interp, native and native-O1: exit 42, secs 0.1, and a tail of exactly 30 lines / 3467 bytes (limit 30 lines / 4096 bytes). The tail is the END of the output (ends with `LAST-LINE-MARKER`). 200 lines of output reduced to 30.
- TIMEOUT records:
  - interp: state TIMEOUT, exit 124, tail 303 bytes (the interpreter step-limit diagnostic plus stdout `started`).
  - native and native-O1: state TIMEOUT, secs 2.4 and 2.3, tail `started`.
  - The native `exit` is 1. That is the exit status of the killed process on Windows, not the program's. It is correctly classified by `state`, so this is a minor note only.
- The failing ids were reported as new failures outside the baseline and the exit was 1, as expected. The log is bounded, with about 4 KiB per record.
- CRASH is covered by the synthetic self-test with a stub `crash`. I did not construct a real native crash.

### No regression of existing behaviour
- Normal gate with `--changed compiler/interp/interp.ax`, `-j 2`: `TOTAL 568 PASS 568 FAIL 0`, `TASKGATE T449d exit=0`, archcheck clean, smoke-check OK.
- A second run with the cache: `CACHED 59, miss 4, uncacheable 185, verification sample mismatch none`, exit 0. Cache behaviour is unchanged. Failing results were never cached and still are not, and `rc`/`tail` are emitted only for FAIL_STATES.
- Readers of the JSON:
  - `taskgate.py` consumes `axtest --json`.
  - `tools/gatecheck.py` reads only `results[].state/id/mode/message`. These are unchanged and the new `rc`/`tail` keys are additive.
  - `taskctl.py` does not parse taskgate JSON.
  - `fullrun.py` is not present in the tree.
  - No consumer broke.
- Passing results in the `--json` output are unchanged, so the output size does not grow for clean runs.

### Affected-map time budget
- The `compiler/interp` row now selects 200 affected ids / 512 results. Measured: axtest 702.6 s, wall 712.6 s (about 11.9 min) at `-j 2` on the shared machine, cold cache. A second run took 663.7 s with the cache. Both are well under the ~20 min bound set in the task.
- That figure includes `tests/std/async` and `e11_5_executors`. The report measured its own five async groups at 10 m 17 s, which is consistent.

### Findings
- None blocking.
- Minor: `axtest` has no direct self-test for `rc`/`tail` in `--json`. `test_failure_tail_is_bounded_by_bytes` calls `axtest.failure_tail` directly, and the taskgate end-to-end tests cover the JSON path through the stub.
- Minor: the exit of a killed TIMEOUT process is platform-dependent (1 on native Windows, 124 from the interpreter).

All acceptance items are met: self-tests pass, the check-map passes, the demo shows kind and tail in both the log and the JSON, and the report lists exact files.

VERDICT: PASS round=0
