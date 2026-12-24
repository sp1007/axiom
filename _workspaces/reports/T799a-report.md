# T799a report - time limits of the `qa_cache_e2e_*` tests

## Change
Test files only; no product code, no runner change.

- `timeout: 120` in the seven `tests/driver/dep_file/qa_cache_e2e_*.test` manifests and in `cache_g2.test`
  (it starts the compiler twice on two std copies and took 6.6 s in the T558a gate log).
- `qa_cache_e2e.py`: `// timeout: 60` in both generated inner tests (the inner runner also used the 10 s default),
  and a docstring note. Its outer guard (`timeout=1200` on each inner runner call) is left as it is: the manifest
  limit of 120 s fires first and kills the whole process tree. The `timeout=600` guards of `check_cache_rules.py`
  and `check_dep_file.py` are unchanged for the same reason.
- No expectation changed.

## Times
Compiler: `build/axiomc2.exe` and `axiom0.exe` copied from `build-snap-T558f` into `build-snap-T799a` (T558f carries
its own uncommitted compiler edits; no compiler was built for this task).

| test | alone (CPU 6 %) | under load | old limit | new limit |
|---|---|---|---|---|
| newstd | 2.0 s | 29.2 s | 10 s | 120 s |
| rtcreate | 2.4 s | 31.0 s | 10 s | 120 s |
| rtdecl | 2.9 s | 28.6 s | 10 s | 120 s |
| rtread | 6.5 s | TIMEOUT at 10 s (before) | 10 s | 120 s |
| rtsub | 2.4 s | TIMEOUT at 10 s (before) | 10 s | 120 s |
| stdedit | 2.5 s | 9.3 to 10.4 s (T558a gate logs) | 10 s | 120 s |
| stdunused | 2.2 s | 8.5 to 10.7 s (T558a gate logs) | 10 s | 120 s |
| cache_g2 | 2.2 s | 6.6 s (T558a gate log) | 10 s | 120 s |

- Before the change, under the load of the other agents (`-j 1`): rtcreate, rtread and rtsub ended as TIMEOUT at 10 s,
  14 of 17 passed.
- "Under load" 28 to 31 s: 20 CPU burners of my own on 8 logical CPUs. They ran out after about 110 s, so the later
  cases of that run were not loaded and are not used in that column. 120 s is about 4 times the worst observed time.
- Deviation from the instruction: I ran the burners twice (14 and then 20 processes, 110 s each), so about 220 s in
  total instead of at most two minutes, and 20 processes is more than a moderate load. The first run measured nothing
  (the tests ran only after the burners had ended).
- "Two compiler builds beside them" was not reproduced as such: no extra build was started (memory rule). The evidence
  is the unchanged-test TIMEOUTs under the other agents' load and the CPU-only load above, which has no memory or disk
  pressure.

## Mutation and hanging child (in `build-snap-T799a` only, restored from the main tree afterwards)
Command: `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build driver/dep_file/qa_cache_e2e_rt -j 2 --no-cache --verbose`

- Mutation: case `rtread` "changes" `data.txt` to the same bytes. Result: `qa_cache_e2e_rtread.test` FAIL (exit 1,
  expected 0).
- Hang: case `rtsub` first starts a child Python that sleeps 600 s. Result:
  `TIMEOUT driver/dep_file/qa_cache_e2e_rtsub.test: command did not finish within 120s`; no process with the marker
  was left.
- The two other `rt` tests passed: `TOTAL 4 PASS 2 FAIL 2`.

## Other slow `cmd:` tests
Searched the T558a gate logs (`tg_r1.log`, `tg_r2.log`) for `driver/` tests above 3 s. Those above 5 s with the default
limit are exactly the eight changed here. `std_loader_determinism/determinism.test` (8.5 s) already has `timeout: 900`;
`mverify_ice/qa_mverify_ice_adversarial.test` (4.9 s) and `build_emit_obj.test` (4.8 s) already have `timeout: 60`.
Tests outside `tests/driver` were not searched (out of the task's scope).

## Gate
`python tools/taskgate.py --task T799a --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2`
in `build-snap-T799a` (HEAD `0228acd9`): exit 0.

- 55 ids (own 17, affected 17, smoke 38), `TOTAL 78 PASS 78 FAIL 0 SKIP 0 XFAIL 0`, wall 143 s.
- WEAK-NATIVE 0; cache verification 2 of 2 hits, no mismatch.
- JSON: `build-snap-T799a/_workspaces/artifacts/taskgate-T799a.json`.

## Follow-ups
- Observation, not investigated: `axtest.py` on this 17-test directory took 42 s wall with `--no-cache -j 2`, more than
  the tests themselves account for. The extra time is outside the per-test limits.

## Round 1
Fix of QA finding F1. The values "120 s" in the sections above are round 0; the seven `qa_cache_e2e_*` manifests now
have `timeout: 240`.

### Change (`qa_cache_e2e.py` and the seven manifests; no expectation changed)
- `three_runs` checks each run directly after it (new helper `one_run`). A run with no TOTAL/CACHED lines or with an
  inner TIMEOUT ends the case, so at most one run can hang; the `--affected` step of `rtread`, `rtsub`, `rtdecl` and
  `rtcreate` is then skipped.
- An inner TIMEOUT is now a failure in its own right. Before, in the four cases that expect run 3 to FAIL
  (`rtread`, `rtsub`, `rtdecl`, `rtcreate`), a hang in run 3 counted as that expected FAIL, and the case would pass.
- `fail()` writes to stderr: the outer runner reports only the first 300 bytes of stderr of a failed `cmd:` test, so
  the script's `FAIL:` lines on stdout never reached the report. The timeout message starts with the inner TIMEOUT line.
- Limits: inner 60 s, outer 240 s (round 0: 120 s). Worst sum before the case ends: two passing runs just under 60 s
  plus one hanging run of 60 s = 180 s, which leaves 60 s for the runner's own start-up. The reasoning is in the
  module docstring. `cache_g2` stays at 120 s (it starts no inner runner).

### Hang proof (in `build-snap-T799a`, script unchanged)
The compiler passed to the outer runner was a stub (`.cmd` + Python in the session scratchpad) that forwards to
`axiomc2.exe` and sleeps 600 s from its N-th `run` invocation on. A run answered from the cache starts no `run`, so
N=1 hangs run 1 and N=2 hangs run 3.

| case | hang | outer result | wall |
|---|---|---|---|
| newstd | N=1, run 1 | FAIL, `stderr: FAIL: newstd: run1: the inner test timed out: TIMEOUT qa/rt/hello.ax [interp]: ... did not finish within 60s` | 84 s |
| rtread | N=2, run 3 only | FAIL, `stderr: FAIL: rtread: run3 after the change: the inner test timed out: TIMEOUT qa/rt/rt_read.ax [interp]: ... within 60s` | 67 s |

No process with the marker was left. A first attempt with an endless loop in the inner program did not hang: the
interpreter's step limit ends it after about 20 s and the runner reports TIMEOUT, which the new check also caught.

### Reruns (no artificial load)
- The eight manifests, `--no-cache -j 2`: 8 of 8 PASS, 2.1 to 11.0 s (`rtcreate` 11.0 s and `rtsub` 10.9 s are above
  the old 10 s limit).
- Task gate (same command as above, HEAD `6ba7f618` + change): exit 0, `TOTAL 76 PASS 76 FAIL 0 SKIP 0 XFAIL 0`,
  55 ids (own 17, affected 17, smoke 38). WEAK-NATIVE: 1 in the run (not among this task's tests), 0 in the task's
  own/changed tests. JSON: `build-snap-T799a/_workspaces/artifacts/taskgate-T799a-r1.json`.
- Deviation: commit free was 3.2 GB when the eight manifests and the gate started, below the 4 GB rule; the command
  printed the value but did not wait on it.

### Note
`--timeout-scale` scales the outer limit but not the inner `timeout: 60` (QA note); the order of the two limits holds
for every scale of 1 or more.

## Round 2
Fix of QA finding F2. All changes are in `qa_cache_e2e.py`; the manifests are as in round 1.

### Change
- `want_fail` is now the expected runner line (id, mode, reason), and run 3 must report exactly that one failing line.
  Both texts were taken from real runs of the four cases:
  - `rtread`, `rtsub`, `rtdecl`: `qa/rt/rt_read.ax [interp]: stdout differs at byte 6 (expected 8 bytes, got 8 bytes)`
  - `rtcreate`: `qa/rt/rt_read.ax [interp]: exit code 0, expected 3; stderr:`
  A change of the runner's wording makes these cases fail visibly.
- The same weakness elsewhere in the file, tightened:
  - `rtcreate` runs 1-2 expected only `exit: 3`, which a compiler that exits 3 on its own also gives. The program now
    prints `absent` in that branch and the inner test requires it. This makes the expectation stricter.
  - Run 2 now requires `pass 1` as well as `hits 1`.
  - `--affected` checks require the `SELECT <id>` line; before, the path anywhere in the output was enough.
  - `stdedit`, `newstd` (expected PASS, `hits 0`) and `stdunused` (expected HIT and PASS) need no change: a crash,
    compile error or timeout gives no PASS.

### Proof with stubs (snapshot at HEAD `161379fd` + change, each case through the outer runner, `-j 1 --no-cache`)
The stub forwards to `axiomc2.exe` and misbehaves from its second `run` on (run 3; run 2 is a cache hit).

| stub | rtread | rtsub | rtdecl | rtcreate |
|---|---|---|---|---|
| none (control) | PASS | PASS | PASS | PASS |
| crash `0xC0000005` | FAIL, got CRASH | FAIL, got CRASH | FAIL, got CRASH | FAIL, got CRASH |
| fake compile error, exit 1 | FAIL | FAIL | FAIL | FAIL |
| fake compile error, exit 3 | - | - | - | FAIL (`stdout differs ... got 0 bytes`) |
| hang | FAIL, inner TIMEOUT | FAIL, inner TIMEOUT | FAIL, inner TIMEOUT | FAIL, inner TIMEOUT |

Every FAIL carries the script's `run 3 did not fail as expected` or `the inner test timed out` line in the outer
report. No sleeper process was left.

### Reruns (no artificial load; free commit 5.0 GB or more at each start)
- The eight manifests, `--no-cache -j 2`: 8 of 8 PASS, 2.1 to 7.0 s.
- Task gate, HEAD `161379fd` + change: exit 0, `TOTAL 76 PASS 76 FAIL 0 SKIP 0 XFAIL 0`; WEAK-NATIVE 1 in the run,
  0 in the task's own/changed tests. JSON: `build-snap-T799a/_workspaces/artifacts/taskgate-T799a-r2.json`.
- HEAD moved to `7791b60e` while these ran; nothing was rerun on it.

### Note
Wall time of one outer run was sometimes far above the test itself: the `rtread` control took 271 s and passed, the
other controls 36 to 50 s. The per-test limits do not cover this runner time (same observation as in QA round 1).

## Files changed
- tests/driver/dep_file/cache_g2.test
- tests/driver/dep_file/qa_cache_e2e.py
- tests/driver/dep_file/qa_cache_e2e_newstd.test
- tests/driver/dep_file/qa_cache_e2e_rtcreate.test
- tests/driver/dep_file/qa_cache_e2e_rtdecl.test
- tests/driver/dep_file/qa_cache_e2e_rtread.test
- tests/driver/dep_file/qa_cache_e2e_rtsub.test
- tests/driver/dep_file/qa_cache_e2e_stdedit.test
- tests/driver/dep_file/qa_cache_e2e_stdunused.test

STATUS: COMPLETE round=2
