# T476a report

Fix for `abi/win64_simd/win64_vec_abi_lir.test`, which failed with AX_TARGET_FEATURE_MISMATCH after T476: `call_chain` calls an avx2 function but lacked the feature.

## Changes
- Added `@target_feature("avx2")` on `fn call_chain` in `tests/abi/win64_simd/win64_vec_abi_lir.ax`. The `.test` expectations are unchanged.
- Removed the 2026-12-09 admission block (3 comment lines and the id `abi/win64_simd/win64_vec_abi_lir.test`) from `_workspaces/baseline-failures.txt`.

## Verification
- `python tools/build_axiomc.py --out build-T476a/build`: BUILD-AXIOMC OK. The fixed point holds (axiomc2 == axiomc3).
- `python tools/axtest.py --compiler build-T476a/build/axiomc2.exe -j 2 abi/win64_simd`: TOTAL 1 PASS 1 FAIL 0.
- `python tools/ci_hosted.py --check`: CI-HOSTED CHECK OK.
- I did not run the smoke suite or archcheck. The change is one test source line plus the baseline file.

## Files changed
- tests/abi/win64_simd/win64_vec_abi_lir.ax
- _workspaces/baseline-failures.txt
- _workspaces/reports/T476a-report.md

STATUS: COMPLETE
