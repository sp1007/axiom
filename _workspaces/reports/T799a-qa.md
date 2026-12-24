# T799a QA - time limits of the `qa_cache_e2e_*` tests

## Round 0

Judged in `build-snap-T799a` (HEAD `0228acd9` + change; `tests/driver/dep_file` identical to the main tree).
Mutations ran in a private copy (session scratchpad, `t799aqa/`). No compiler build. Commit free 5.6-5.8 GB at each start.

### Checks

1. **Diff changes only time limits: PASS.** `git diff -- tests/driver/dep_file`: eight `timeout: 120` lines, two
   `// timeout: 60` lines in the generated inner tests, one docstring note. No expectation changed.
2. **The 8 manifests, uncached: PASS** (8/8 in each run; `axtest.py ... driver/dep_file/qa_cache_e2e
   driver/dep_file/cache_g2 --no-cache --progress`; other agents active). Seconds:

   | test | `-j 1` (CPU 33 %) | `-j 2` (CPU 59 %) | `-j 2` + 4 burners, 55 s |
   |---|---|---|---|
   | rtread | 2.3 | 2.7 | 6.7 |
   | rtsub | 6.3 | 6.3 | 3.9 |
   | rtcreate | 2.1 | 2.7 | 10.5 |
   | rtdecl | 2.3 | 2.6 | 4.9 |
   | newstd | 1.8 | 2.3 | 4.1 |
   | stdedit | 6.1 | 6.1 | 3.5 |
   | stdunused | 1.8 | 2.3 | 7.3 |
   | cache_g2 | 1.6 | 2.2 | 6.0 |

   `rtcreate` at 10.5 s would have failed under the old 10 s limit. Two compiler builds were not started (memory rule).
3. **A wrong result still fails: PASS.** Mutation: `stdunused` edits the loaded `std/core/prelude.ax` instead of
   `cmp.ax`. The manifest is FAIL (exit 1); the script reports "run 3 should stay a cache hit".
4. **A hanging child ends as TIMEOUT and leaves no process: PASS.** Compiler stub whose `run` starts a child that
   sleeps 600 s, case `newstd` through the outer runner: `TIMEOUT driver/dep_file/qa_cache_e2e_newstd.test ...
   within 120s`; no stub or sleeper process 5 s later.
5. **Inner failure is reported, not hidden by the outer limit: FAIL** (finding F1).
6. **Slow tests outside the paths: PASS.** `std_loader_determinism` has `timeout: 900`, `mverify_ice` and
   `build_emit_obj` have `timeout: 60`. The T558a logs and the cache's `durations.json` show no other
   `tests/driver` `cmd:` test above 3 s with the default limit.

### Findings

**F1 (must fix).** `tests/driver/dep_file/qa_cache_e2e*.test` (`timeout: 120`) with `qa_cache_e2e.py` inner
`// timeout: 60`: the outer limit is not larger than the inner limits that add up in a real hang.
`three_runs` executes run 1 **and** run 2 before it looks at run 1 (`s1`, `s2`, then the check). A failed run 1 is
not stored, so run 2 executes the hanging test again: 60 s + 60 s plus runner overhead.

- Expected: the inner `TIMEOUT qa/rt/hello.ax [interp]` and the script's `FAIL:` line reach the report.
- Actual: the inner runs took 60.8 s and 60.7 s (run directly, 2 m 1.7 s wall); through the manifest the outer
  runner fires first at 120.2 s with only `command did not finish within 120s`.
- Repro: in a copy of the tree, set `compiler = [<stub>]` in `qa_cache_e2e.py` `main`, where the stub sleeps on
  `run` and forwards every other command to `axiomc2.exe`; run `driver/dep_file/qa_cache_e2e_newstd`.
- Fix (either): `timeout: 180` in the seven `qa_cache_e2e_*.test` manifests, or check `s1` before running `s2`
  in `three_runs`. No expectation needs to change.

### Notes (no change required for this gate)

- `cache_g2` and `check_dep_file.py`/`check_cache_rules.py` keep inner guards of 600 s, above the outer limit, so a
  hung compiler there is reported by the outer TIMEOUT. The inner guard would add little.
- `--timeout-scale` scales the outer limit but not the inner `timeout: 60` (`axtest.py` only exports
  `AXTEST_TIMEOUT_SCALE`; the inner runner is started without the option).
- Follow-up outside the task: `tests/lir/simd/check_split_no_v256.test` is a `cmd:` test with the default limit and a
  recorded 7.9 s.
- Seen with a first, unsuitable stub that hung on every command (also `--features`): one sleeper stayed alive after
  the runner ended. I stopped it (my own process). It is not caused by this change and was not investigated.

### Gate

`python tools/taskgate.py --task T799a --compiler build/axiomc2.exe --build-dir build --exclude-requires
axiom0-internal -j 2` in the snapshot: exit 0, `TOTAL 78 PASS 78 FAIL 0 SKIP 0 XFAIL 0`; archcheck clean (286 files,
0 violations); BASELINE OK, failing ids none; WEAK-NATIVE 0; unmatched changed files none; cache 37 CACHED, 0 miss,
13 uncacheable, 20 of 42 hits re-verified with no mismatch; memgate not run (no `compiler/` or `std/` change).
Affected set: the 17 `driver/dep_file` ids (directory named by `cache-inputs:`); smoke seed 2543064231.
JSON: `build-snap-T799a/_workspaces/artifacts/taskgate-T799a-qa.json`.

## Files changed

## Round 1

Judged in `build-snap-T799a` (HEAD `6ba7f618` + change; `tests/driver/dep_file` identical to the main tree). No
compiler build, no artificial load. Commit free 5.3 GB at the start.

### Checks

1. **F1 (round 0): fixed.** Stub compiler (session scratchpad, `axiomc2.exe` behind it) that sleeps 600 s from its
   N-th `run` on, case manifest run through the outer runner in a private copy:

   | hang | case | outer result | leftover sleeper |
   |---|---|---|---|
   | run 1 | newstd | FAIL, stderr `newstd: run1: the inner test timed out: TIMEOUT qa/rt/hello.ax ... 60s` | none |
   | run 3 | rtread | FAIL, stderr `rtread: run3 after the change: the inner test timed out: ...` | none |
   | run 2 | rtsub | FAIL, stderr `rtsub: run2: the inner test timed out: ...` | none |

   Run 2 is normally a cache hit; for that row the private copy removed the cache before run 2.
2. **Every expected FAIL is the right FAIL: not met** (finding F2). TIMEOUT is rejected; a crash and a compile error
   are not.
3. **Mutation: still fails.** `stdunused` editing `prelude.ax`: manifest FAIL, stderr `stdunused: run 3 should stay a
   cache hit`.
4. **No expectation weaker than at HEAD: PASS** (whole diff of `qa_cache_e2e.py` read). The run 1, run 2 and run 3
   conditions are unchanged; the new early returns follow a `fail()` call; the TIMEOUT check and the stderr output
   make the script stricter and more informative.
5. **The eight manifests, `--no-cache -j 2`: PASS**, `TOTAL 8 PASS 8 FAIL 0`, 2.0 to 7.5 s per test (private
   `--cache-dir`). Gate evidence taken over from the implementer: `TOTAL 76 PASS 76 FAIL 0` (not rerun).

### Findings

**F2 (must fix).** `tests/driver/dep_file/qa_cache_e2e.py`, `three_runs`, `if want_fail and s3["fail"] != 1`: any
failure of run 3 counts as the expected FAIL, because the runner's `FAIL` total includes CRASH and compile errors.

- Expected: in `rtread`, `rtsub`, `rtdecl` and `rtcreate` a compiler that crashes or rejects the program in run 3
  fails the case.
- Actual: the outer manifest is PASS (run 3 executed, 2 `run` invocations) for: crash `0xC0000005` in `rtread` and
  `rtsub`; `exit 1` with a fake `error[E0001]` in `rtread`, `rtcreate` and `rtdecl`.
- Repro: stub as above with "crash" or "compile error" from the second `run` on, then run
  `driver/dep_file/qa_cache_e2e_rtread`.
- This is the same at HEAD, so it is not a regression of the change; it is in the task's file and contradicts the
  acceptance line "a wrong result still fails".
- Fix: let `want_fail` name the expected runner line and require it in the output of run 3. The real messages today:
  `FAIL    qa/rt/rt_read.ax [interp]: stdout differs at byte 6 ...` (`rtread`, and by construction `rtsub`,
  `rtdecl`) and `FAIL    qa/rt/rt_read.ax [interp]: exit code 0, expected 3; stderr: ` (`rtcreate`).

### Notes

- Runner wall time, not caused by this change: with 8 tests of 2-9 s each, one snapshot run took 7 m 56 s, and
  another printed all 8 PASS and then spent more than 9 minutes before its summary (at `cache.prune()` over the
  shared cache, by the code path; I stopped that run, my own). The machine's disk was busy (99-151 %). The per-test
  limits do not cover this time.

## Files changed

## Round 2

Judged in `build-snap-T799a` (`161379fd` + change; `tests/driver/dep_file` identical to the main tree; main HEAD
`7791b60e` differs from `161379fd` only under `spec/` and `_workspaces/`). Whole diff of the directory read. No
compiler build, no artificial load, free commit 5.2 GB at the start.

**Correction to round 1:** the "crash" stub used `os._exit(0xC0000005)`, which raises `OverflowError` in Python, so
those rows were in fact a plain exit 1. F2 stood on the compile-error rows. This round uses a real status
`0xC0000005` (runner: CRASH, `died with status 3221225477`).

### Checks

1. **F2: fixed.** Each case run with a fresh temporary directory; the stub misbehaves from its second `run` (run 3):

   | stub | rtread | rtsub | rtdecl | rtcreate |
   |---|---|---|---|---|
   | none | OK | OK | OK | OK |
   | real crash `0xC0000005` | FAIL (CRASH) | FAIL (CRASH) | FAIL (CRASH) | FAIL (CRASH) |
   | compile error, exit 1 | FAIL | FAIL | FAIL | FAIL |
   | compile error, exit 3 | - | - | - | FAIL |
   | hang | FAIL, inner TIMEOUT | FAIL, inner TIMEOUT | FAIL, inner TIMEOUT | FAIL, inner TIMEOUT |

   Hang through the outer runner (`rtcreate`): FAIL with the inner `TIMEOUT` line in stderr. No sleeper left.
2. **Tightened spots: PASS.** `three_runs` and `selected` fed with made-up runner output: the right line is
   accepted; another reason, a CRASH line, two failing lines, a passing run 3, a run 3 hit and a run 2 hit without
   a pass are refused; `SELECT <id>` is accepted, the path on an UNMATCHED line and a longer id are not. A compiler
   that exits 3 on its own from run 1 fails `rtcreate` at run 1. Each condition is equal to or stricter than at HEAD.
3. **Expected lines: PASS.** They hold the test id, mode, byte offset, byte counts and exit codes only; no path or
   time. The `rtcreate` line requires an empty stderr, so a future compiler warning would fail the case visibly.
4. **Manifests, `--no-cache -j 2`: PASS**, `TOTAL 8 PASS 8 FAIL 0`, 2.1 to 2.6 s per test (private `--cache-dir`).
   Gate evidence taken over: `taskgate-T799a-r2.json`, exit 0, `TOTAL 76 PASS 76 FAIL 0 SKIP 0 XFAIL 0`, no failing
   ids, BASELINE OK, archcheck clean, WEAK-NATIVE 0 in the task's tests.

### Findings

None.

### Note (not blocking)

A compiler that runs nothing and exits 0 in run 3 still passes `rtcreate`: the runner stops at the exit code, so its
line `exit code 0, expected 3` does not show whether the program read the new file. This is neither a crash nor a
compile error, HEAD accepts it too, and `rtread`, `rtsub` and `rtdecl` check the output of the new data.

## Files changed

VERDICT: PASS round=2
