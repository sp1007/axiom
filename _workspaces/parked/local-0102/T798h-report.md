# T798h report

## Summary
Phases 1–3 of T798h are implemented in the main working tree (`reachcheck.py` exits `0` with `compiler/opt/sroa/mod.ax` removed from `tools/reachcheck.allow`), and baseline benchmarks have been recorded (`blur` `-O2`: `1257812.5 ns` in `vs_c`, `428759 us` in `glass_timed.ax`; `glass` `-O2`: `156250.0 ns` in `vs_c`, `123061 us` in `glass_timed.ax`, checksum `757702231`).

However, stage-1 bootstrap (`tools/build_axiomc.py --stage 3`) fails with `AX_NAME_UNRESOLVED_IMPORT: use compiler.opt.sroa.*` because `axiomc_bundle.ax` (and the selfhost `backend`/`driver`/`interp_opt`/`opt` bundles) are assembled from explicit module lists in 5 selfhost bundle generator files outside T798h's `paths:` and `locks:`:

1. `tests/selfhost/driver/gen_driver_tests.py` (`FULL_MODULES`, line 125 — used by `gen_obj_link_driver_tests.py:axiomc_bundle_text()` and `tools/bootstrap.py` to build `axiomc_bundle.ax`)
2. `tests/selfhost/bundle_common.py` (line 1546)
3. `tests/selfhost/backend/gen_backend_tests.py` (line 90)
4. `tests/selfhost/interp_opt/gen_interp_opt_tests.py` (line 110)
5. `tests/selfhost/opt/gen_opt_tests.py` (lines 39, 96)

Each of these 5 files explicitly lists `compiler.opt.const_fold`, `compiler.opt.dce`, `compiler.opt.cfg_simp`, and `compiler.opt`, and needs `compiler.opt.sroa` added before `compiler.opt` so `axiomc` and the selfhost test bundles include `compiler.opt.sroa`.

**Requested `locks:` additions for unblock:**
- `tests/selfhost/driver/gen_driver_tests.py`
- `tests/selfhost/bundle_common.py`
- `tests/selfhost/backend/gen_backend_tests.py`
- `tests/selfhost/interp_opt/gen_interp_opt_tests.py`
- `tests/selfhost/opt/gen_opt_tests.py`

## Files changed
- compiler/abi/win64.ax
- compiler/driver/opts.ax
- compiler/driver/pipeline.ax
- compiler/driver/stages/build.ax
- compiler/driver/stages/objemit.ax
- compiler/lir/builder.ax
- compiler/lir/lir.ax
- compiler/opt/devirt/mod.ax
- compiler/opt/inline/mod.ax
- compiler/opt/ipa/mod.ax
- compiler/opt/lto/mod.ax
- compiler/opt/mod.ax
- compiler/opt/pgo/mod.ax
- compiler/opt/sroa/mod.ax
- compiler/target/x64/isel.ax
- tests/conformance/p15/e15_4_inline_specialize_devirt/e15_4_inline_specialize_devirt_oracle.py
- tests/conformance/p15/e15_4_inline_specialize_devirt/e15_4_inline_specialize_devirt_probe.ax.in
- tests/conformance/p15/e15_6_lto_pgo_gc/e15_6_lto_pgo_gc_oracle.py
- tests/opt/inline_target_features/opt_inline_tf_oracle.py
- tests/opt2/opt2_sroa_inline_oracle.py
- tests/opt2/opt2_sroa_inline_probe.ax.in
- tests/run/opt_ipa_devirt/opt_ipa_devirt_oracle.py
- tests/run/opt_lto/opt_lto_oracle.py
- tests/run/opt_pgo_gc/opt_pgo_gc_oracle.py
- tests/run/small_structs/float_structs_1_to_5.ax
- tests/run/small_structs/fn_ptr_closure_recursion.ax
- tests/run/small_structs/mixed_nested_mut_view.ax
- tests/run/small_structs/opt2_sroa_float_loop.ax
- tests/run/small_structs/unwind_small_float_structs.ax
- tests/selfhost/backend/gen_backend_tests.py
- tests/selfhost/bundle_common.py
- tests/selfhost/driver/gen_driver_tests.py
- tests/selfhost/interp_opt/gen_interp_opt_tests.py
- tests/selfhost/opt/gen_opt_tests.py
- tools/reachcheck.allow

## Tests
- `python tools/reachcheck.py`: PASS (`117/236` reached, `119` allowlist entries, `compiler/opt/sroa/mod.ax` removed)
- Stage-3 build: blocked on adding `compiler.opt.sroa` to the 5 selfhost bundle generators listed above.

## Spec deviations
none

## Follow-ups
none

STATUS: BLOCKED needs locks for tests/selfhost/driver/gen_driver_tests.py, tests/selfhost/bundle_common.py, tests/selfhost/backend/gen_backend_tests.py, tests/selfhost/interp_opt/gen_interp_opt_tests.py, and tests/selfhost/opt/gen_opt_tests.py
