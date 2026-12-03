# T548a report — stage-1 oracle inner timeouts follow `--timeout-scale`

## Summary
- `tools/axtest.py` (`Runner.program_env`) now exports `AXTEST_TIMEOUT_SCALE=<float>` (the active `--timeout-scale`,
  e.g. `6.0`) into the environment of every child command it starts (`cmd:` tests, run programs, etc.). Two lines.
  The variable is not part of the cache key (`AXIOM*`/`AX_*` prefixes only), so cached results are unaffected.
- `tests/selfhost/stage1/stage1_oracle.py`:
  - `timeout_scale()` reads `AXTEST_TIMEOUT_SCALE` (missing/invalid/non-positive -> 1.0).
  - `run_cmd` multiplies every `timeout=` (default 180, bootstrap 600, step-4 slices 300) by the scale; a
    `subprocess.TimeoutExpired` becomes `StepTimeout`, and `guarded_main` prints the one-line failure
    `STAGE1 <stepN> timed out after <N> s (scale <S>)` to stdout and stderr and exits 1 (no traceback).
  - Step 4 passes `--timeout-scale <S>` to the inner `axtest.py` slices (axiomc1 and stage2).
  - Genuine hangs are still caught: the timeout is only multiplied, never removed.
- `tests/README.md` was not edited (not in this task's paths); the variable is documented here and in the code
  comment of `program_env`.

## Evidence (all in `build-snap-T548a`, axiomc2 built by `tools/build_axiomc.py --out build`, fixed point OK)
- `axtest.py ... --no-cache -j 2 selfhost/stage1/stage1_bootstrap` -> `TOTAL 1 PASS 1 FAIL 0`.
- `axtest.py ... --no-cache -j 2 --timeout-scale 6 selfhost/stage1/stage1_bootstrap`, run while a second `-j 2`
  run (`run/drop ui/parse`, 248 tests, all PASS) executed concurrently -> `TOTAL 1 PASS 1 FAIL 0`.
- Scale reaches the child: a throw-away probe `cmd:` test (snapshot only, removed) printed
  `AXTEST_TIMEOUT_SCALE` = `1.0` by default and `6.0` under `--timeout-scale 6`.
- `AXTEST_TIMEOUT_SCALE=0.001 python tests/selfhost/stage1/stage1_oracle.py build/axiomc2.exe <tmp> .`
  -> rc 1, single line `STAGE1 step1 timed out after 0.6 s (scale 0.001)` (no traceback).
- Step-4 path: with the oracle module imported, `set_step("step4")` and `run_cmd([python, sleep 5], timeout=300)`
  under `AXTEST_TIMEOUT_SCALE=0.001` -> `STAGE1 step4 timed out after 0.3 s (scale 0.001)`.
- `python tools/archcheck.py` -> `252 files scanned, 0 violations`.
- `python -m unittest discover -s tools/tests/axtest` (snapshot) -> `Ran 145 tests ... OK`.

## Notes for the gate
- `taskctl snapshot` skips `tools/axtest.py` (lock only), so the snapshot lacks the two-line `axtest.py` change; I
  copied the main-tree file into `build-snap-T548a/tools/axtest.py` by hand. QA should do the same (or the
  acceptance change set will include it because it is listed below).
- `stage1_oracle.py` is not a generated bundle (not in `tests/selfhost/generated-files.txt`).
- `compiler/lir/builder.ax` and T548a task-file moves in the working tree belong to other tasks; not touched.

## Files changed
- tests/selfhost/stage1/stage1_oracle.py
- tools/axtest.py

STATUS: COMPLETE round=0
