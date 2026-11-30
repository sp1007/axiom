# T449d Report — taskgate records failing-result kind + output tail; compiler/interp selects the async groups

## Summary
1. `tools/axtest.py` (lock): `Outcome` gets `rc` and `tail`. `run_proc` remembers the last process of the
   running entry (thread-local), `execute_entry` attaches, to every outcome in `FAIL_STATES`
   (FAIL/XPASS/CRASH/TIMEOUT), that process's exit status and `failure_tail(stderr, stdout)`: stderr, then a
   `--- stdout ---` line and stdout when both carry text, CRLF folded, last 30 lines, at most 4096 bytes.
   `--json` results carry `rc` and `tail` for failing states only (passing results are unchanged, so the
   cache and the JSON size are unaffected; only PASS results are cached).
2. `tools/taskgate.py`: new `failure_records()` builds `failures` (id, mode, state, exit, secs, message, tail,
   cached) in the `--json-out` document; the Markdown log prints, after `Failing ids:`, a compact
   `FAILED <id> [<mode>] <state> (<secs>s)` line, an indented `exit N; <message>` line and the tail
   (each line prefixed `    | `).
3. `tools/affected_map.txt`: the `compiler/interp` row now also lists `tests/run/async tests/ui/async
   tests/std/async tests/conformance/p11/e11_4_async tests/conformance/p11/e11_5_executors`.
   Measurement (decision rule: all five stay if the row stays under ~20 min): the five async groups = 171 test
   ids / 439 results, `--no-cache -j 2` in the snapshot (axiomc2 built there), on the shared machine:
   `TOTAL 439 PASS 439 FAIL 0`, wall 10 m 17 s. With the existing row (run/basic, run/intrinsics,
   selfhost/interp: 26 ids, seconds) the row stays well under 20 min, so `tests/std/async` and
   `e11_5_executors` are included. `axtest_affected.py --check-map` -> MAP-CHECK OK.
4. Self-tests (`tools/tests/taskgate/test_taskgate.py`): a synthetic FAIL (40 stderr lines + stdout; checks
   tail is the END, <= 30 lines, `exit` 1), TIMEOUT (`timeout: 1` + sleep; checks `secs >= 1`, tail) and CRASH
   (stub `crash`; non-null exit, tail) with the JSON records and the log lines; a clean gate has no records;
   `failure_tail` byte bound (4096) and stderr/stdout joining.

## Verification (evidence)
- `python tools/tests/taskgate/run_selftests.py` -> `SELFTEST 47 tests, 0 failures, 0 errors` (3 new).
- `python tools/tests/axtest/run_selftests.py` -> `SELFTEST 145 tests, 0 failures, 0 errors`.
- Demo, in `build-snap-T449d` (axiomc2 built there with `tools/build_axiomc.py --out build`):
  `taskgate --task T449d --compiler build/axiomc2.exe --changed @<spec/README.md> --extra run/basic/zz_t449d_demo_fail.ax
  --json-out ...` with a scratch test `// exit: 7` returning 42. Log:
  `FAILED run/basic/zz_t449d_demo_fail.ax [interp] FAIL (3.3s)` / `    exit 42; exit code 42, expected 7; stderr: `
  (same for `[native]`, `[native-O1]`), `TASKGATE T449d exit=1 (new failures outside the baseline: ...)`;
  `failures` in the JSON has the three records (state FAIL, exit 42, secs). A second scratch test with a wrong
  `stdout:` expectation printed through `axtest --json`: `rc` 83, `tail` = `Xin chào thế giới` in all three modes.
  Scratch tests were removed from the snapshot afterwards.

## Decisions
- Tail attached in `execute_entry` (one place) from the thread-local last process, instead of editing each of
  the ~15 failure sites: a failing entry's last spawned process is the one whose output the failure concerns
  (a mismatch/timeout/crash is decided on that process); a failure with no process (runner error, static)
  gets `rc` null and an empty tail.
- stderr first, then stdout: the message of most failures already quotes stderr; stdout covers programs that
  print their diagnostics.
- Failure records are kept for FAIL_STATES only (XFAIL are expected, not records).

## Files changed
- tools/taskgate.py
- tools/axtest.py
- tools/affected_map.txt
- tools/tests/taskgate/test_taskgate.py

STATUS: COMPLETE round=0
