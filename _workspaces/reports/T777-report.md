# T777 report

Fix for `conformance/p18/e18_7_windows_artifacts/e18_7_static_lib_conformance.test` (T541 verbatim-symbol rule).

## Change
- `e18_7_static_lib_oracle.py`: added `@no_mangle` to `pub fn leaf_affine` in `m1_leaf_math_with_long_member_name.ax`
  (the definition bound by `extern "C" { fn leaf_affine }` in `m3_entry_api.ax`), same as T541 did for
  `tests/link/lib/coff_lib_oracle.py`. `private_leaf_bias` stays unannotated.
- Re-read the rest of the oracle for the same pattern (Axiom `pub fn` + `extern "C"` import of one name in one
  compilation): none. `entry_compute`/`lib_renamed_triple` in `app_strip.ax` are imports of the lib only;
  `nonexistent_*`, `unw_caller_frame`, `clash_fn`, `c_live_accumulate` have no Axiom definition. No assertion weakened,
  no compiler source touched.
- Removed the architect's T777 admission block (comment + `e18_7_static_lib_conformance.test` line) from
  `_workspaces/baseline-failures.txt`.

## Verification (scratch dirs under the session scratchpad, not any build-snap-*)
- Oracle with post-T541 compiler `_workspaces/artifacts/compiler-cache/axiomc2_O1_a15b54322331d416.exe`:
  `E18-7-STATIC-LIB-CONFORMANCE-OK`, rc 0.
- Oracle with pre-T541 `build/axiomc2.exe`: `E18-7-STATIC-LIB-CONFORMANCE-OK`, rc 0.
- `nm --print-armap multi_strip.lib` archive index: `dead_alpha_entry`, `leaf_affine`, `dead_beta_entry`, `entry_compute`,
  `triple_val`, `lib_renamed_triple` (no `_<digits>` suffix, no `private_leaf_bias`).
- `python tools/axtest.py --compiler <a15b compiler> --no-cache -j 2 --filter conformance/p18/e18_7_windows_artifacts
  --filter link/lib`: TOTAL 16 PASS 16 FAIL 0 (WEAK-NATIVE 0).

## Files changed
- tests/conformance/p18/e18_7_windows_artifacts/e18_7_static_lib_oracle.py
- _workspaces/baseline-failures.txt

STATUS: COMPLETE round=0
