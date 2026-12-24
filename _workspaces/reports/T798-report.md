# T798 report

## Status
Complete. Fix made and measured, both mutations done, task gate passed.

## Reproduction
In `build-snap-T798` (HEAD 6ba7f618 + this change), with the reduced `axiomc1` of a plain `build_axiomc.py --out build`:
`build/axiomc1.exe check --json --std-root std tests/ui/parse/bug_struct_no_name.ax` prints
`axiomc1: stage-1 stub reached #02477` and exits 97. The input manifest says `"stage1_bundle":"reduced"`.

## Cause
`fixedpoint_oracle.py` step 2 (`bootstrap.py --check-both-opt`, bundle default `full`) builds the complete `axiomc1`.
Step 3 (`build_axiomc.py` without a flag, default `reduced` since T794) then rebuilt the reduced one over it. Steps 4 and 5
ran that reduced compiler on programs that are not the compiler.

## Solution
Step 3 passes `--full-stage1-bundle`, so it reuses the complete `axiomc1` of step 2
(log: `REUSED ... build\axiomc1.exe`). The module docstring says why.

No check was removed or changed. `axiomc1` is again the complete compiler, as before T794, so every comparison proves what it
proved then. No extra memory and no extra build: step 2 already built the complete `axiomc1` before this change, and the
reduced rebuild of step 3 is gone.

## Counts
| | json_checked | run_checked |
|---|---|---|
| before T794 (same selection rules on `f5896b60^`: 9 ui + 8 run) | 17 | 8 |
| after | 17 | 8 |

## Measurements (machine shared with other agents)
- Complete stage 1 (axiom0 -> `axiomc1`): peak commit 4512.7 MB, peak working set 4105.7 MB, 347 s.
- Reduced stage 1, for comparison: 3218.2 MB, 194 s.
- Oracle run alone (`--timeout-scale 3`): `FIXEDPOINT-PARITY OK ... json_checked=17 run_checked=8`, rc 0, 2049 s
  (the `-O0` chain was built fresh); `FIXED-POINT` O1 and O0 OK. Lowest free commit of the machine during the run: 1231 MB
  (all processes, not only this run).

## Mutations (copies of the oracle in the scratch folder t798/, snapshot tree untouched)
- M1, `axiomc2` builds the `.obj` at the other optimisation level: `FAIL: --emit=obj (O0) mismatch between axiomc1 (dir_a)
  and axiomc2 (dir_b) on tests/run/numeric/boundary.ax`, rc 1.
- M2, `--full-stage1-bundle` removed: `FAIL: check --json mismatch between axiomc1/axiomc2/axiomc3 on
  tests/ui/parse/bug_struct_no_name.ax`, rc 1.

## Other tests that can run a reduced axiomc1
- `tests/selfhost/stage1/stage1_oracle.py`: handles it (T794; `stage1_bundle_of` line 172, `reached_stub` line 182).
- `tests/selfhost/obj_link_driver/axiomc_e2e_oracle.py:267` looks at `axiomc1.exe` first, but reuses it only when the manifest
  matches the complete bundle text, so a reduced one is rejected. No change.
- Fallback to `axiomc1` only when `axiomc2` is absent (a stage-1-only build directory), outside `paths:`, not changed:
  the `get_axiomc` candidate lists in `tests/conformance/p15/*/*oracle.py`, `tests/conformance/p18..p20/*/*oracle.py`,
  `tests/opt/optir_verify_bounds/optir_verify_bounds_oracle.py:28`, `tests/opt2/opt2_sroa_inline_oracle.py:208`,
  `tests/fmt/if_comptime/if_comptime_oracle.py:154` and many `tests/run/*/*oracle.py`
  (for example `tests/run/opt_bce/opt_bce_oracle.py:804`). A normal build has `axiomc2`, so they do not reach it.
- `tests/build/stage1_bundle/*`: run the reduced compiler on purpose.
- Seen on the way, not this task: `tests/opt/inline_target_features/opt_inline_tf_oracle.py:143` calls `build_axiomc.py` with
  `--compiler` and `-o`, which it does not accept. Reached only when no `axiomc` exists.

## Tool tests
`python -m unittest discover -s tools/tests/build_axiomc`: 70 tests OK (5 skipped), including
`test_reuse_inside_fixedpoint_oracle_and_axiomc_e2e_oracle`.

## Task gate
`taskgate.py --task T798 --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2` in
`build-snap-T798`: exit 0, `TOTAL 60 PASS 60 FAIL 0 SKIP 0 XFAIL 0`, 39 planned ids (own 1, affected 1, smoke 38,
overlapping), `selfhost/fixedpoint/fixedpoint.test` PASS in 664.2 s, `BASELINE OK; BASELINE NOW PASSING:
selfhost/fixedpoint/fixedpoint.test`, archcheck 286 files 0 violations, WEAK-NATIVE 0 in own tests, no cache mismatch,
memgate not required (no compiler/ or std/ change), wall 1700 s. `harness_check.py` OK.
Affected set: `selfhost/fixedpoint/fixedpoint.test` (the changed file is in its directory); no unmatched file.

## Memory note
The test builds the complete stage 1 (4512.7 MB peak commit), more than the 3.2 GB of the reduced one that the current
start thresholds assume. It did so before this change too (step 2). The gate started with 5147 MB of free commit, and the
lowest free commit of the whole machine during it was 59 MB, with other agents' work running at the same time (I did not
split that figure by process). Whoever runs this test beside another build should allow about 4.5 GB for it.

## For the orchestrator
At accept, remove this line from `_workspaces/baseline-failures.txt` (outside `paths:`):
`selfhost/fixedpoint/fixedpoint.test   harness:reduced-stage1   T798`

## Files changed
- _workspaces/reports/T798-report.md
- tests/selfhost/fixedpoint/fixedpoint_oracle.py

STATUS: COMPLETE round=0
