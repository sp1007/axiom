# T493a QA

## Round 0

Scope: snapshot `build-snap-T493a/` = HEAD 5191dff2 + only `tests/perf/own_scaling/own_scaling.py` and `.test`.
Compiler: reused the `build/axiomc2.exe` already built inside the snapshot (sha256 96b285ff...). It is up to date for this
HEAD: no source under compiler/, tools/, bootstrap/ or std/ is newer than the exe, and the change set touches no compiler source.
The main working tree was not tested.

`taskctl changes T493a`: no REFUSED line (only the report and the 2 test files are staged; the report's "ignored line" note refers to the STATUS line).

### Checks

1. Still catches a superlinear regression (PASS)
   - `OWN_SCALING_INJECT=quadratic`, units 100, samples 1, rounds 3, limit 8: `FAIL own scaling: own(100) -> own(400) ratio exceeded 8.00 in all 3 round(s): 85.00, 39.26, 68.51`, exit 1.
   - With the real test parameters (units 200) round 1 gave own(200)=0.33s vs own(800 -> 3200 units)=48s (ratio about 145). I stopped that run after round 1, since each 3200-unit compile takes about 250 s wall. Under heavy load that compile could exceed the 300 s step timeout and print SKIP (exit 0). This affects only the manual self-check, not the normal run.
   - Mild regression, my own mutation (the 4N input generated with 1.25x the units, wrapper in the scratchpad, script untouched): ratios 10.07, 10.95, 10.91 -> FAIL. A 25% input inflation is already caught.
   - The inject hook is read only from `OWN_SCALING_INJECT == "quadratic"`. Neither the `.test` nor `tools/axtest.py` sets or references it. Without it `gen_sizes == sizes`, so the normal check is unchanged. If the variable leaked into a normal run it would make the test fail, never pass, so it cannot weaken the check.
2. Passes alone and loaded (PASS)
   - Alone (machine idle, 4-5% CPU): 3 direct runs gave round-1 ratio 6.72, 6.82, 6.75 (ratio_cpu 6.82/6.87/6.75, ratio_wall 6.72/6.82/6.76), OK each time. Through the real harness, `axtest.py --no-cache -j 1 perf/own_scaling`, `TOTAL 13 PASS 13`.
   - Loaded: `axtest -j 2 --no-cache run` plus 4 busy-loop processes ran concurrently, giving 83-89% total CPU. 3 runs all passed in round 1: ratio 6.67 (cpu 7.43, wall 6.67), 6.80 (6.80/6.98), 6.98 (6.98/7.38). Wall own time of the 800-unit size rose from 2.2 s to 4.0-4.6 s, so the load was real.
   - Side observation, not caused by T493a: the concurrent `run` group had 1 FAIL, `run/async/oracle_aio_wait/timeout_zero_and_positive.ax [native-O1]` (interp/native stdout differs), a timing-sensitive test failing under saturated CPU. It is not in `baseline-failures.txt` and is not in this task's change set. The full gate (not mine) should treat it as load flake or a follow-up candidate; it is not a T493a finding.
3. Decision rule (PASS, with a margin note)
   - A round's ratio is min(median CPU-scaled ratio, min-wall ratio); the test fails only if all 3 rounds exceed 8. Min of two estimators cannot hide a true regression because a real superlinear pass raises both: in the 1.25x mutation both estimators were about 10-11 in rounds 1-3 (round 2 CPU ratio 16.7, wall 10.95), and in the quadratic injection both were far above 8.
   - Load inflates the small-size sample at most as often as the large one, and interleaving plus min/median per size keeps the two estimators from both being deflated in the same way. A true 2x ratio regression (about 13.6 against the 6.8 baseline) would be caught with large headroom; the smallest regression reliably caught is about 20% above the limit (ratio > about 8.0-8.2), which matches the intent ("ratio 16 must fail").
   - The check does not become trivial: the pass condition requires only one round with ratio <= 8 when `own` is truly healthy (about 6.8), and noise on an idle machine is about +-0.1.
   - Margin: baseline 6.7-7.0 (alone and loaded) against limit 8 is about 15-19%. Linear would be 4; the real scaling is already notably superlinear (exponent about 1.4 between 200 and 800 units, and the 1.25x mutation shows steeper growth above that). The 3-round confirmation absorbed the load seen here (up to 7.4 for a single estimator), but a heavier spike plus a slight `own` regression could eventually produce a false FAIL. Recommended follow-up (not blocking): an architect task to find out why `own` is 6.8 rather than about 4 (cache or allocation behaviour in `compiler/own`) or to re-baseline the limit with data. This is a performance question, not a test-robustness defect, and the task scope says the limit stays unchanged.
4. Windows-only API use (PASS)
   - `GetProcessTimes` via `ctypes` works (cpu values read in every run). Failure paths return None. I forced `child_cpu_seconds` to return None: the script falls back to share=1.0 (`cpu=n/a`), prints `own_cpu_est` = wall own time and passed with ratio 6.72. So it degrades to the old wall-clock check plus a median estimator, never worse than before. On non-Windows `getrusage(RUSAGE_CHILDREN)` delta is used. The share is capped at 1, so a multi-threaded child cannot inflate the estimate.
   - Minor: it uses the private `Popen._handle`, wrapped in try/except, so a Python change would only trigger the fallback.
5. archcheck (PASS): `archcheck: 252 files scanned, 0 violations`.

Other: `own_scaling.test` only gains comments (cmd, timeout 900 and directives unchanged); no `nocache:` is needed, since the input is generated and the compiler binary is in the cache key. Acceptance "no other test changed" holds (2 files, both under `paths`). The test never runs Axiom natively, so there is no native-evidence concern. No spec deviation.

Findings: none blocking. Non-blocking: thin margin follow-up (above); the unrelated `timeout_zero_and_positive` load flake.

Files changed by QA: none (this report only).

VERDICT: PASS round=0
