# T426a QA report

## Round 0

Gate for T426a (tests-only: `std/async/reactor` `iocp_completion_wakeup.ax` and `qa_reactor_timer_edge_cases.ax` made
deterministic under load). Everything below ran inside `build-snap-T426a` (HEAD f4b36657 plus the task change set),
`-j 2` at most, compiler `build/axiomc2.exe`, `--no-cache` for the own-test and stress runs.

### Build and change set
- `taskctl.py changes T426a`: no `REFUSED` line. It stages the report and the two test files only (plus my added test
  once listed under `## Files changed` below). Neither id is in `_workspaces/baseline-failures.txt`, and that file is unchanged.
- Snapshot build: `python tools/build_axiomc.py --out build` gave `BUILD-AXIOMC OK`, axiomc2
  sha256 `e10dbc7ffad71967db9b5e428c8c21dd2982cdeb09c95fef1b957df798d58057`, fixed point and `STAGE0-GUARD OK`.
- `python tools/archcheck.py` (inside taskgate): `270 files scanned, 0 violations`.
- Scope check: no change under `bootstrap/axiom0`, no shared file (`axtest.py`, CMake, CI, `codes.def`, `pipeline`) touched, no
  `// xfail`, no `native-after`, `modes: interp native` unchanged in both tests (the runner also runs native-O1).

### Diff review against HEAD (no assertion weakened)
`git diff HEAD -- tests/std/async/reactor` read in full.
- `iocp_completion_wakeup.ax`: expected line `OK iocp_completion_wakeup 11 AXIOM-IOCP!\n` unchanged. The fixed path became
  `build/t426_iocp_<16 hex>.bin`. All checks kept (reactor handle, wake, open, write result 11, flush, reopen, read result 11,
  byte-exact payload compare, exit codes 1..8). Added `aio_close` + `remove` on the early-return paths 3, 4, 5(remove), 6.
  Dropped only the unused `address_of` intrinsic (path pointer is now a heap buffer).
- `qa_reactor_timer_edge_cases.ax`: expected line `OK qa_reactor_timer_edge_cases 1 1 1 1 1\n` unchanged. Section 1 is now
  `run_tie_scenario`: the same 10 timers, same FIFO check over all 10 ids, plus a new stricter precondition (`active_count() == 10`
  and nothing fired after the registration sweep). `tie_ok = setup_ok && tie_out.tie_ok`, so an unchecked setup can never pass
  and a disturbed setup is retried with a doubled lead (500 ms .. 8 s, 5 attempts) instead of being accepted. This is stronger,
  not weaker. Sections 2 (cancellation counts, `next_deadline_ns`, `advance_to`), 3 (interval clamp, `reset`, `new_next > old_next`,
  short sleeps only feed "at or after" style checks), 4 (offset-7 read "PAYLOAD!") and 5 (`reclaimed == 2`, zombie reuse) are
  byte-identical in their checks. Section 5 loop caps went 64 -> 2000 turns; they exit as soon as `in_flight_count() == 0`, so
  this only widens a hang guard.

### Scratch-path scheme and cleanup
- Name `build/t426_<tag>_<16 hex>.bin`; digits = `monotonic_ns() ^ (buffer address << 24)`. `monotonic_ns` is QPC based (100 ns
  tick); heap addresses differ between concurrently running processes, so variants and parallel invocations get different names.
  No pid is available in `std.core.host` (only `thread_current_id`), so uniqueness is probabilistic but with a negligible
  collision chance (needs the same 100 ns tick and compensating address bits). Note, not a FAIL.
- Cleanup: iocp test removes the file on every path after creation (each early return closes the handle first, then removes);
  the qa test removes unconditionally after section 4 (remove of a never-created file is harmless). Only the process-exit paths
  skip `heap_free(path_buf)`, which is irrelevant for a scratch buffer.
- Evidence: after 40 loaded + 20 alone invocations plus the mutation runs, `ls build-snap-T426a/build/t426*` and `ls build/t426*`
  both report no such file. `grep -rn t426_ tests std` shows only these two tests use the name, so no other test shares the root cause.

### Own tests and the added adversarial test
`python tools/axtest.py --compiler build/axiomc2.exe --no-cache -j 2 std/async/reactor`:
`TOTAL 27 PASS 27 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0` (24 existing + my 3 results: interp, native, native-O1).
Added `tests/std/async/reactor/qa_t426a_scratch_name_unique.ax`: generates 64 names back to back from live buffers with the
scheme copied verbatim, checks length 36, character set `[0-9a-f]` for the digits and pairwise distinctness, and prints an exact
`stdout: OK qa_t426a_scratch_name_unique 64 36 1`. It passes in all three variants. (Copy of the scheme, so it proves the scheme
and the same-tick edge case, not the two tests directly.)

### Native-evidence spot-proof (mutation, snapshot only)
Scratch copies `zz_mut_edge.ax` (expected `... 1 1 1 1 0`) and `zz_mut_iocp.ax` (expected `AXIOM-IOCQ!`) in
`build-snap-T426a/tests/std/async/reactor`, command `python tools/axtest.py --compiler build/axiomc2.exe --no-cache -j 2 zz_mut_`:
`TOTAL 6 PASS 0 FAIL 6`; every one of interp, native and native-O1 reported `stdout differs at byte 39 / 38`. The copies were
deleted afterwards. The native legs compare exact stdout, so they are live. (Both tests also exit 0 only on full success, with
distinct non-zero exits on every failure path.)

### Determinism stress (driver in the session scratchpad, `stress.py <snap> 20 alone|load`)
Each invocation: `python tools/axtest.py --compiler build/axiomc2.exe --no-cache -j 2 iocp_completion_wakeup qa_reactor_timer_edge_cases`
(2 ids x 3 variants = 6 results).
- Alone, 20 consecutive invocations: all `TOTAL 6 PASS 6 FAIL 0` (120 results).
- Loaded: 4 busy Python processes plus 2 concurrent identical axtest invocations per round, 20 rounds = 40 invocations:
  `SUMMARY invocations_ok 40 invocations_failed 0` (240 results), log `build-snap-T426a-qa-stress-load.log`.
  The loaded scenario matches the failing scenario the implementer reproduced before the fix (5 of 10 invocations failed).
  I did not re-run the HEAD versions, to keep the machine free for the gate; the implementer's before-fix evidence plus the
  root-cause analysis (fixed shared file under 3 variants x concurrent invocations) is consistent with the code diff.

### Taskgate
`python tools/taskgate.py --task T426a --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --json-out _workspaces/artifacts/taskgate-T426a.json`
(log `build-snap-T426a-qa-taskgate.log`), wall time 8583 s (143 min, inside the 240 min cap).

| part | ids | results | PASS | FAIL | SKIP | XFAIL |
|---|---|---|---|---|---|---|
| own | 9 | 27 | 27 | 0 | 0 | 0 |
| affected | 111 | 228 | 226 | 1 | 1 | 0 |
| smoke | 35 | 58 | 58 | 0 | 0 | 0 |
| total (dedup) | 151 | 301 | 299 | 1 | 1 | 0 |

- Affected-set derivation: the two changed tests, my added test, and 108 `selfhost/*` ids pulled in by the rule "tests/selfhost/generated-files.txt
  is in the test's directory". That file shows as modified in the snapshot only because `taskctl snapshot` regenerates the bundle
  list; it is not part of the task's change set (`taskctl changes` does not stage it). So the selfhost part is an over-selection by
  the harness, harmless but costly (about 2 h). `UNMATCHED`/`UNRESOLVED`/`MAP-NOTE`/`DEFERRED`: none. Cache line: `CACHED 0, miss 27,
  uncacheable 124, mismatch none`. WEAK-NATIVE: 3 in the run, 0 in the task's own/changed tests. Skip: `selfhost/drop/drop_oracle.test`
  (requires axiom0-internal, excluded by the command).
- Smoke: 35 ids (all top-level groups + the always-included `run/str/hello.ax` (Xin chào thế giới), `ui/typeck/type_unknown.ax`,
  `diff/002-arithmetic.ax`, `archcheck`), 58/58 PASS.
- One failure outside the baseline: `selfhost/stage1/stage1_bootstrap.test`, `STAGE1 step4 timed out after 300 s (scale 1)` after 755.8 s on
  the loaded machine (a load-related timeout). Re-run alone with the prescribed scale:
  `python tools/axtest.py --compiler build/axiomc2.exe --no-cache --timeout-scale 6 -j 1 selfhost/stage1/stage1_bootstrap` gives
  `TOTAL 1 PASS 1 FAIL 0`. It does not reproduce, and the change set (two reactor tests) cannot reach the stage-1 bootstrap, so it is
  not caused by the task. Reported as a load-sensitive timeout for the architect (see Follow-ups); it counts as PASS under the load-timeout rule.

### Findings
None blocking.
Notes:
1. Name uniqueness has no pid component (see above); negligible but not provable. Optional hardening: a pid intrinsic, if std ever gets one.
2. `taskgate` over-selects the whole `selfhost` group whenever the snapshot's regenerated `tests/selfhost/generated-files.txt` shows as a
   changed file (143 min for a two-file test change). Harness follow-up for the architect.

### Follow-ups
- Architect: `selfhost/stage1/stage1_bootstrap.test` step 4 uses a fixed 300 s budget that is exceeded on a loaded 4-core machine
  (755 s wall); consider a load-tolerant budget (it passes alone with `--timeout-scale 6`).
- Architect: exclude `tests/selfhost/generated-files.txt` from the taskgate change set (it is a build product, ADR-0054 D2).

### Files changed
- tests/std/async/reactor/qa_t426a_scratch_name_unique.ax

VERDICT: PASS round=0
