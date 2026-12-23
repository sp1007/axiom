# T651c report — test tools run on Linux; `axtest` runs Linux programs natively or through WSL

Round 0, agent T651c-impl. Developed in `build-snap-T651c`; the finished files were copied to the main tree in one step
(main tree was clean on these paths before; imports of the copied tools checked).

## What changed
- `tools/hostenv.py` (new): executable suffix, default compiler path, peak memory and exit state of a child (`Popen`
  with `os.wait4`, Win32 on Windows), WSL path form (`wslpath`, once per drive), `linux_runner()`,
  `run_target_program()`, `python` shim on `PATH` for oracles (POSIX only), oracle SKIP helpers.
- `tools/axtest.py`: a `run`/`diff` test with a Linux target is built with `--target` and run directly (Linux) or through
  `wsl.exe --exec` (Windows); without a runner the native legs are SKIP "no Linux runner (<why>)".
- `memgate.py`, `taskgate.py`, `perf.py`, `fuzz.py`, `progfuzz.py`: no fixed `.exe` names or default paths.
- `gatecheck.py`, `gen_selfhost_bundles.py`, `axtest_cache.py`: no change needed.
- `tests/README.md`: section "Linux programs" and the new directive and oracle protocol.
- No behaviour change for existing tests on Windows.

## Names other tasks need
- Condition "Linux programs can run here": **`skip-unless: runner linux`** (in Python: `hostenv.linux_runner()`).
  `tests/run/linux_sys/*.test` should switch from `skip-unless: tool wsl` to it (not edited here).
- A Linux oracle that cannot run its Linux part must do its host checks and then call **`hostenv.skip(reason)`**: it
  prints `SKIP: <reason>` as the last line and exits 77, which axtest reports as SKIP. Both are required, so exit 77
  alone stays an ordinary exit code. `tests/link/elf_image` (and its `qa/` oracle) still reports PASS without WSL until
  its owner does this.
- Settings: `AXIOM_WSL_DISTRO`, `AXIOM_WSL` (path of `wsl.exe`; `none` = no WSL).

## Decisions (and why)
- `wsl.exe --exec` reports death by signal N as exit status N (verified: SIGSEGV gives 11). A small `python3 -I -c`
  wrapper inside WSL marks signals on stderr, so a crash is CRASH and `exit(11)` stays 11. It also passes the test's
  `env:` to the program only (no `WSLENV`) and ends the program if `wsl.exe` was killed on a timeout. A distribution
  without `python3` therefore counts as "no Linux runner".
- On a Linux-target `run` test the `interp` leg still runs on the host; only native legs depend on the runner.
- A Windows-target program on a Linux host is SKIP "no Windows runner" instead of an execution error.
- Linux-target `run`/`diff` tests are never cached: the runner environment is not part of the key.
- On Linux the default compiler of every tool is `build/axiomc2` (there is no `axiom0` there).
- One self-test (`test_flags_target_std_root_reach_the_compiler`) pinned `target: x86_64-windows`; it now uses
  `stub-none`, which runs on every host and still checks that `--target` reaches the compiler.

## Cache and result formats
Record and JSON formats are unchanged. The runner hash changes (as with any `axtest.py` edit; `hostenv.py` is now part
of it), so the first gate of a new snapshot runs with a cold cache. Gates already running use their own tool copies and
their entries stay valid for them.

## Evidence
Compiler for the real-compiler runs: copied from `build-snap-T651/build` into `build-snap-T651c/build`.

| Check | Windows | WSL Ubuntu-26.04 (Python 3.14, temp directory, removed) |
|---|---|---|
| `tools/tests/axtest` | 147 OK | 147 OK (1 skipped) |
| `tools/tests/hostenv` | 20 OK (3 POSIX-only skipped) | 20 OK (1 skipped) |
| `tools/tests/memgate` | 65 OK | 65 OK |
| `tools/tests/taskgate` | 54 OK | 54 OK |
| `tools/tests/gatecheck`, `memsched` | 39 OK, 46 OK | not run |

- ELF fixture through WSL (`test_elf_fixture_pass_and_both_failures`): right output PASS, wrong stdout FAIL, wrong exit
  code FAIL. Without WSL (`AXIOM_WSL=none`): SKIP, never PASS. A missing distribution is covered with a stub `wsl`.
- Smoke, `--smoke --seed 651 -j 2 --no-cache --baseline`: `TOTAL 59 PASS 59 FAIL 0 SKIP 0 XFAIL 0`, `BASELINE OK`.
  Everything passed, so the old runner was not re-run for comparison.
- Affected manifests (`--affected` of the change set): 22/22 PASS, `WEAK-NATIVE 0`.
- `archcheck`: 279 files, 0 violations. No C or Axiom source changed, so there was no build.
- WSL: `--help` of the tools works, and `gen_selfhost_bundles.py --force` produces all 163 bundles byte-identical to the
  Windows ones.
- Not tested: a real `axiomc` Linux build through the runner (the driver has no `--target x86_64-linux` yet, T651b).
  The full `taskgate` was left to the QA gate. `perf`, `fuzz`, `progfuzz` were only checked for start-up on Linux.

## Follow-ups (outside this task's paths)
1. `tools/bootstrap.py` (T651a): use `hostenv.Popen` / `hostenv.peak_bytes`; until then memgate B6 (and the self-build
   peaks of B5) report no peak on Linux.
2. `tools/perf.py` size report parses PE only; an ELF output gives zero section sizes.
3. On Linux `ru_maxrss` can include the memory of the starting tool, so small peaks have a floor of a few tens of MB.
4. `tests/run/linux_sys/linux_sys.py` and `qa_linux.py` call `wsl.exe` themselves and ignore `AXIOM_WSL_DISTRO`;
   `hostenv.linux_runner()` / `run_target_program` can replace that.
5. Observed, not changed: the cache `prune` pass over the shared cache takes well over a minute at the end of a
   single-test run.

## Fix round 1

**F1 (false PASS) fixed.** Through WSL a run now counts only with proof. The wrapper ends every run it completes with
`\x01AXRUN <token> X <status> | S <signal> | E <reason>` on its own stderr; `<token>` is random per run.
`LinuxRunner.decode` removes exactly that line, checks that it agrees with the `wsl.exe` exit status, and otherwise
returns a runner failure: the entry is FAIL with "the Linux runner failed (wsl.exe exit status N, no valid completion
marker): <what wsl.exe said>", and `run_target_program` raises `OSError`. A failure to build the command (`wslpath`,
a program outside a drive) is also FAIL instead of an exception. This replaces the "marks signals" wrapper described
above; `command()` now returns `(argv, env, token)`.

**Same error elsewhere:**
- Native Linux route: the status comes from the kernel and a failed exec raises, so those are distinct. But with
  `SIGCHLD` inherited as ignored, Python reports exit 0 for every child. `hostenv` now restores the default on import
  (also in the wrapper), and a lost status counts as killed, never as success.
- Probe: it decides only run or SKIP-with-reason and requires exit 0 and `x86_64` on stdout; no program status is
  involved. A wrapper that is broken after a good probe now FAILs.
- Windows-host programs: a failed start raises (FAIL) or gives a loader status (CRASH). No change.
- Found while testing the route: `wsl.exe` returns when the main process ends, so output that a child of the program
  wrote later was lost and a WSL run could accept less output than a native one. The wrapper now forwards stdout and
  stderr until both are closed; a stream that never closes gives TIMEOUT, as natively.
- Not changed (older behaviour, follow-ups): `run --interp` cannot tell a compile error (exit 1) from a program that
  exits 1; a failing `--features` probe turns modes into SKIP; a `cmd:` test that expects exit 1 with no output passes
  if its script crashes.

**Limits:** a program that deliberately reads the token from `/proc/$PPID/cmdline` could imitate the marker; its output
alone cannot. An `xfail:` test with a runner failure shows XFAIL with the reason, as for any other failed start.

**New cases** (`test_hostenv.py`): marker decoding; a fake `wsl.exe` that exits 0 without a marker, dies mid-output,
sends another run's marker, a wrong status or a cut marker (each FAIL, with `exit:` 0 and 1) plus a conforming control;
real programs that print the marker text, close their descriptors, end without a newline, write 3 MB to each stream,
leave a writing child, kill the wrapper, or cannot start; ignored `SIGCHLD` (POSIX). Timeout and signals were already
covered. QA's `test_qa_t651c.py` passes unchanged.

**Evidence**
- Windows: `taskgate --task T651c -j 2` in the refreshed snapshot: self-tests axtest 147, gatecheck 39, hostenv 29,
  memgate 65, memsched 46, taskgate 54, all OK; `archcheck` 0 violations; `WEAK-NATIVE 0`; memgate not applicable.
  Tests: 81 results, 80 PASS, 1 `TIMEOUT` (`driver/dep_file/qa_cache_e2e_rtcreate`, 10.7 s under load, limit 10 s),
  so the gate command itself exited 1. Run alone: PASS with `--timeout-scale 6`, and PASS in 2.7 s with the default
  limit. Log: `build-snap-T651c/_workspaces/artifacts/taskgate-T651c-fix1.log`.
- WSL (temporary directory, removed): axtest 147 (1 skipped), memgate 65, taskgate 54, hostenv 29 (6 skipped,
  Windows-only), all OK. The first hostenv run had one error from a new test of mine that is Windows-only and was not
  marked; fixed and rerun.

## Files changed
- tools/hostenv.py
- tools/axtest.py
- tools/memgate.py
- tools/taskgate.py
- tools/perf.py
- tools/fuzz.py
- tools/progfuzz.py
- tools/tests/hostenv/run_selftests.py
- tools/tests/hostenv/test_hostenv.py
- tools/tests/hostenv/test_qa_t651c.py
- tools/tests/axtest/stubcc.py
- tools/tests/axtest/test_axtest.py
- tools/tests/axtest/test_cache.py
- tools/tests/taskgate/test_taskgate.py
- tests/README.md

STATUS: COMPLETE round=1
