# T651c QA — test tools run on Linux; `axtest` runs Linux programs natively or through WSL

## Round 0

Tested in `build-snap-T651c` (HEAD 1842883 + the change set, `build/axiomc2.exe`). The change-set files are identical
in the main tree and the snapshot. WSL: Ubuntu-26.04, temporary directory `/tmp/qa-t651c.*`, removed afterwards.

### Findings

**F1 (MAJOR, false PASS): a Linux program that never ran can be reported PASS.**
- `tools/hostenv.py`, `LinuxRunner.decode` and `_WRAPPER`; used by `tools/axtest.py` `exec_variant`.
- `decode` takes any exit status of `wsl.exe` as the program's own, unless the `AXSIG` or `AXERR` marker is there.
  Nothing proves that the program was started.
- `wsl.exe` returns 1 when the exec inside the distribution fails. Observed with the real `wsl.exe`:
  `wsl.exe -d Ubuntu-26.04 --exec /no/such` gives exit 1 and `execvpe(/no/such) failed` on stderr. So `python3`
  becoming unavailable after the probe gives the same, and so does an uncaught error of the wrapper itself (exit 1).
- Expected: FAIL (or CRASH) for a runner failure. Actual: `PASS` for a test with `exit: 1` and no stdout/stderr
  expectation (any `wsl.exe` status that equals the expected `exit:` does this).
- Repro: `python tools/tests/hostenv/run_selftests.py`, test
  `test_qa_t651c.BrokenRunnerTests.test_program_that_never_started_is_not_a_pass`
  (a stub `wsl` passes the probe, then exits 1; result `run/e1.ax [native]: PASS`). It fails today.
- Suggested fix: the wrapper writes a completion marker with the status on every path where the program ran (as it
  already does for signals), and `decode` reports a spawn error ("Linux runner failed, wsl exit N: <stderr>") when
  the marker is missing. A stub `wsl` used by tests has to follow the same protocol.

### Notes (not blocking)

- N1: `tests/link/elf_image` and its `qa/` oracle still report PASS without WSL (engineer's report; needs its owner).
- N2: `run`/`diff` with a Linux target are never cached (verified: `UNCACHEABLE`, and SKIP with `AXIOM_WSL=none`
  after a PASS). A `cmd:` oracle with `cache-inputs:` that runs Linux programs can reuse its earlier real PASS on a
  host state without WSL, because the runner is not part of the key.
- N3: `tools/tests/test_ci_hosted.py` has 3 failures in `RealRepoTests` (the committed hosted-CI list exceeds its
  time limits with this machine's recorded durations). The same 3 tests also fail with a `git archive` copy of the
  HEAD tools (that copy has one more error, because it is partial). Not caused by T651c; for the architect.

### Checks

Complete task gate (`taskgate.py --task T651c ... --exclude-requires axiom0-internal -j 2`), exit 0:

| part | ids | results | PASS | FAIL | SKIP |
|---|---|---|---|---|---|
| affected | 22 | 22 | 22 | 0 | 0 |
| smoke (seed 1441417966) | 38 | 59 | 59 | 0 | 0 |
| total (dedup) | 60 | 81 | 81 | 0 | 0 |

`BASELINE OK`, `WEAK-NATIVE 0`, `CACHED 0` (cold cache), archcheck 279 files / 0 violations, memgate not applicable
(no `compiler/` or `std/` change), no C or Axiom source changed. Self-tests inside the gate: axtest 147, gatecheck 39,
hostenv 20, memgate 65, memsched 46, taskgate 54, all without failures. The gate ran before the QA test was added.
Log: `build-snap-T651c/_workspaces/artifacts/taskgate-T651c.log`.

The same smoke draw with HEAD's runner (`--no-cache -j 2`): `TOTAL 59 PASS 59 FAIL 0 SKIP 0`. Same result.

Self-tests in WSL (Python 3.14.4): axtest 147, memgate 65, taskgate 54, hostenv 22 (with the QA tests) all pass.
The first runs had failures only because my partial copy lacked `std/` and test sources; they pass with those copied.

Verdict probes (real runner, stub compiler, `target: x86_64-linux` through WSL):
- FAIL: wrong stdout, wrong stderr, wrong exit code, empty output, exit 77, exit 77 with a `SKIP:` line from a
  compiled program, exit 255 with 254 expected.
- CRASH: SIGSEGV (also with `exit: 11` or `exit: 139` expected), SIGKILL, SIGTERM, a forged `AXSIG` marker.
- TIMEOUT: a hanging program and a hanging child; no process left in the distribution afterwards.
- PASS as expected: exit 11, 139, 200, 255.
- `wsl.exe` missing, `AXIOM_WSL=none` or empty, unknown distribution: all 23 tests SKIP with the reason, 0 PASS.
- Broken after the probe: `wsl` exit 255 gives FAIL, -1 gives CRASH, exit 1 with `exit: 1` gives PASS (F1).

By value through WSL: arguments with spaces, quotes, `$`, backticks, `%`, `&&`, newline, empty string and Vietnamese;
an empty environment value and a value with `$` and quotes; binary stdin with CRLF, NUL and 0xFF; a working directory
and program path with spaces, `$`, quotes and Vietnamese. All byte-exact. (`dash` drops the variable `a.b-c`; that is
the shell, not the runner.)

`python` on Windows resolves to the running interpreter with a reduced `PATH`. `hostenv.peak_bytes` equals
`bootstrap.peak_rss_bytes` for a 150 MB child (168144896 both); memgate changed only paths and names.
`--help` of fuzz, progfuzz, perf, memgate and gen_selfhost_bundles works.

Mutations (scratch copy of `tools/`, hostenv self-tests), each detected: signal marker ignored; `SKIP:` line check
removed; no-runner native skip removed; WSL result forced to exit 0.

Not tested: a real `axiomc` Linux build (waits for T651b).

VERDICT: FAIL round=0

## Round 1

Tested the completed snapshot `build-snap-T651c` (HEAD 1842883d + 17 files); the change-set files equal the main
tree. No result obtained from the snapshot before its completion was used. Probes ran from scratch copies of the tools.

### F1: fixed

A run through WSL now counts only with the wrapper's marker (random token) that agrees with the `wsl.exe` status.
`test_qa_t651c.py` is unchanged and passes. No false PASS and no false SKIP found. No new finding.

Real programs through `wsl.exe` (stub compiler, `target: x86_64-linux`):
- PASS, byte-exact: exit 0, 1, 77, 126, 127, 255 with output and no final newline; marker-like text on stderr; a child
  writing after the program exited; a silent background child; the program closing fd 1 and 2.
- FAIL / CRASH / TIMEOUT as they should: the program reads the token from `/proc/$PPID/cmdline`, forges `X 0` and
  exits 3 (FAIL, exit 3); it kills the wrapper with `exit:` 0, 1 or 77 (FAIL "Linux runner failed"); `kill -TERM 0`
  (FAIL); SIGHUP with `exit: 1` (CRASH); exit 77 with a `SKIP:` line (FAIL); wrong late output (FAIL); a child holding
  the pipe, and a hang with closed descriptors (TIMEOUT after the limit). No process was left in the distribution.
- 10 MB of binary data on each stream, stderr without a final newline, exit 0 and 77: byte-exact.
- My own `wsl.exe` process killed mid-run: "Linux runner failed (wsl.exe exit status 1, no valid completion marker)".
- Parent ignoring SIGCHLD on Linux: `hostenv.Popen`, `subprocess.run` and `run_target_program` report 3, 3, 1, 1.

Mutations, each detected by the hostenv self-tests: missing marker accepted; status agreement not checked; token
ignored; wrapper not waiting for the streams; SIGCHLD restore and lost-status handling removed (run in WSL).

### Gate

`taskgate.py --task T651c ... -j 2`: exit 0. 81/81 PASS (affected 22 results, smoke 59, seed 962969964),
`BASELINE OK`, `WEAK-NATIVE 0`, archcheck 279 files / 0 violations, memgate not applicable. 40 ids from the cache,
verification sample 20 of 47 hits, no mismatch. Self-tests: axtest 147, gatecheck 39, hostenv 29, memgate 65,
memsched 46, taskgate 54, all OK. `driver/dep_file/qa_cache_e2e_rtcreate` passed in the gate (5.8 s) and again alone
with `--no-cache` and the default limit. Log: `build-snap-T651c/_workspaces/artifacts/taskgate-T651c-r1.log`.

Self-tests in WSL: axtest 147 (2 skipped), hostenv 29 (6 skipped, Windows-only), memgate 65, taskgate 54, all OK.

### Notes (not blocking)

- A program that reads the token and then writes a marker and kills the wrapper can still imitate a result. This needs
  deliberate effort and is stated in the engineer's report.
- A program that signals its whole process group is a runner failure through WSL (FAIL), not CRASH. Never a pass.
- N1 to N3 of round 0 and the engineer's follow-ups stand.

## Files changed
- tools/tests/hostenv/test_qa_t651c.py

VERDICT: PASS round=1
