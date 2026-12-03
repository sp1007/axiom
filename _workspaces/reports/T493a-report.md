# T493a report — `perf/own_scaling` robust to host load

## Summary
`tests/perf/own_scaling/own_scaling.py` no longer fails on one wall-clock ratio of minima.

- Each compile is run with `subprocess.Popen`; the child's user+kernel CPU time is read with `GetProcessTimes` via `ctypes`
  (`getrusage(RUSAGE_CHILDREN)` delta on non-Windows, plain wall clock if neither works). The compiler's `time: own`
  line (wall time inside the child) is scaled by the child's CPU share `min(1, cpu/wall)` to get `own_cpu_est`.
  The compiler has no CPU-time pass timer, so this is the closest available measure.
- Samples are interleaved (N, 4N, N, 4N, ...) per round (`--samples`, default 3), so load hits both sizes alike.
- A round's ratio is `min(ratio_cpu, ratio_wall)`:
  - `ratio_cpu` uses the per-size median of `own_cpu_est`.
  - `ratio_wall` uses the per-size minimum of the wall `own` time (the old check).
  - Load inflates one estimator or the other. The CPU share is an average over the whole compile, so a single sample can be skewed either way. A superlinear pass inflates both.
- If the round's ratio is over `--limit` (8, unchanged), up to `--rounds` (default 3) rounds are measured. The test FAILs only if every round exceeds the limit. Passing in round 1 ends the test.
- Wall-clock numbers stay on stderr as diagnostics.
- Self-check: `OWN_SCALING_INJECT=quadratic` generates 16N units for the "4N" input. The compiler is untouched.
- `own_scaling.test` only has updated comments (cmd, timeout 900, directives unchanged). No `nocache:` is needed: the test reads only its own generated input and the compiler binary, which is already in the cache key.

## Evidence (all in `build-snap-T493a`, compiler = snapshot-built `build/axiomc2.exe`, sha256 96b285ff..., HEAD 5191dff)
Snapshot build: `python tools/build_axiomc.py --out build --opt O1` gave BUILD-AXIOMC OK. It took 27 min because the machine was shared with T504a.

1. Alone, 5 runs: `python tools/axtest.py --compiler build/axiomc2.exe --no-cache -j 1 perf/own_scaling/own_scaling` gave `TOTAL 1 PASS 1 FAIL 0` on all 5 runs.
   - Other agents (T504a builds and gate) were running at the same time.
   - Direct run: round 1 `ratio_cpu 6.84 ratio_wall 6.82` -> OK.
2. Loaded, 3 runs: while `axtest -j 2 --no-cache run` ran concurrently in the same snapshot, 3 direct runs of the script (the test's command line) all PASSED in round 1:
   - run 1: ratio_cpu 6.70, ratio_wall 7.25, ratio 6.70
   - run 2: ratio_cpu 7.58, ratio_wall 7.45, ratio 7.45
   - run 3: ratio_cpu 7.08, ratio_wall 7.55, ratio 7.08
   - The load runner was killed afterwards (all my axtest/python/axiomc2 processes stopped).
3. Superlinear still FAILs:
   - `OWN_SCALING_INJECT=quadratic python tests/perf/own_scaling/own_scaling.py --compiler build/axiomc2.exe --tmp <dir> --units 100 --samples 1 --rounds 3 --limit 8` printed `FAIL own scaling: own(100) -> own(400) ratio exceeded 8.00 in all 3 round(s): 68.94, 47.73, 51.26`, exit 1.
   - A genuinely superlinear compiler also fails. The stale main-tree `build/axiomc2.exe` (older than T485/T493) gave round ratios 40.67, 41.63 and 28.49 with the CPU-scaled estimator, and FAIL after 3 rounds. (That run was the first version of the script.)
4. `python tools/archcheck.py` in the snapshot: `0 violations` (252 files).
5. No other test changed: only the two files below, both under the task's `paths`.

## Notes and follow-ups
- Even with these measures the ratio alone is 5.8-6.8 and under load 6.7-7.6 against a limit of 8 (linear = 4). The margin is thin. The confirmation rounds are what absorb load. If it ever fails in all 3 rounds on a quiet machine, `own` has regressed. Raising the limit is out of scope (the task says the limit stays meaningful).
- No native-evidence concern: this is a `cmd:` test with `stdout-contains: own scaling` and `exit: 0`; it has no `modes:` and does not execute Axiom natively.

## Files changed
- tests/perf/own_scaling/own_scaling.py
- tests/perf/own_scaling/own_scaling.test

STATUS: COMPLETE round=0
