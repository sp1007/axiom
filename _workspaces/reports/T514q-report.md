# T514q report

## Summary
Updated the 5 `.ax` test sites violating `SPEC-11 AXS-CAP-011` (direct owner read/write while an overlapping `mut_view` is still live) and added a `--profile freestanding` filter to `tests/link/dll/gnu_ld_run_oracle.py`, with zero compiler or stdlib edits and all existing assertions, stdout checksums, and optimizer/conformance coverage preserved:

1. `tests/conformance/p12/e12_3_simd_vectors/tensor_and_matrix_views.ax`: Added `assert(mv.get([0usize, 0usize]) == 99)` immediately after `mv.set([0usize, 0usize], 99)` and moved `assert(mbuf[0] == 99)` to immediately after `mv`'s last use (`mv.init_strided(...)`, which returns `false` without mutating `mbuf`).
2. `tests/conformance/p13/e13_2_volatile_mmio_layout/mmio_wrappers_and_bitfields.ax`: Verified `txmv.write(0x41u8)` via `unsafe { assert(*(txmv.as_mut_ptr() as *const u8) == 0x41u8); }` before `txmv`'s last use, then assigned `bank.tx_byte.val = 0x42u8;` and verified via a fresh `mut_view(bank.tx_byte).as_mut_ptr()`.
3. `tests/run/eval_order_operand_snapshot/qa_adversarial_nested_and_closures.ax`: Copied `let tup0 = tup.0;` immediately after `(tup.1)();` and used `tup0` for printing and the final check so `tup` (which holds a closure capturing `mut_view(cx)`) ends its live range before `print_int(cx)`.
4. `tests/run/opt_bce/qa_round1_soundness_regressions.ax`, `tests/conformance/p15/e15_3_loops_bce/scev_bce_and_range_elimination.ax`, and `tests/run/opt_bce/opt_bce_oracle.py`: Replaced the safe `mut_view(a)`/`mut_view(b)` in `bug_r2_f2_agg_clobber_loop` / `bug_loops_agg_clobber` with `unsafe` raw-pointer indirection (`address_of_mut(a)`/`address_of_mut(b)` → `unsafe { mut_view(*raw) }`, matching `bug_loops_agg_clobber_raw`), preserving the exact loop aggregate-clobber aliasing soundness test and return values.
5. `tests/link/dll/gnu_ld_run_oracle.py`: Skipped `tests/run/` tests whose `t.flags` specify `--profile freestanding` or `--profile=freestanding` (freestanding `@entry _start()` tests intentionally lack `main` and do not link `axiom_rt.obj`).

## Files changed
- tests/conformance/p12/e12_3_simd_vectors/tensor_and_matrix_views.ax
- tests/conformance/p13/e13_2_volatile_mmio_layout/mmio_wrappers_and_bitfields.ax
- tests/run/eval_order_operand_snapshot/qa_adversarial_nested_and_closures.ax
- tests/run/opt_bce/qa_round1_soundness_regressions.ax
- tests/run/opt_bce/opt_bce_oracle.py
- tests/conformance/p15/e15_3_loops_bce/scev_bce_and_range_elimination.ax
- tests/link/dll/gnu_ld_run_oracle.py

## Tests
All build and test commands were run in `build-snap-T514q/` (HEAD `e6a4bdf` + T514q changes):

- `python tools/build_axiomc.py --out build --stage 2` → `BUILD-AXIOMC OK` (`axiomc2.exe` fixed-point verified, `sha256=87ffca94fbff74b4`).
- `python tools/axtest.py --compiler build/axiomc2.exe --no-cache --filter tensor_and_matrix_views.ax --filter mmio_wrappers_and_bitfields.ax --filter qa_adversarial_nested_and_closures.ax --filter qa_round1_soundness_regressions.ax --filter scev_bce_and_range_elimination.ax --filter opt_bce_engine.test --filter e15_3_loops_bce_oracle.test` → `TOTAL 20 PASS 20 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`.
- `python tools/axtest.py --compiler build/axiomc2.exe --smoke` → `TOTAL 54 PASS 54 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`.
- Direct run `python tests/link/dll/gnu_ld_run_oracle.py build/axiomc2.exe <tmp> .` → 1358/1359 passed; both `--profile freestanding` tests (`tests/run/simd/fma_fallback/freestanding_f64x2.ax`, `freestanding_no_float_import.ax`) were skipped; 0 `AX_CAP_CONFLICT_*` failures and 0 `undefined reference to 'main'` failures. The single failure is pre-existing HEAD `tests/run/concurrency/disjoint/disjoint_struct_fields_and_slices.ax` (`AX_CAP_OUTLIVES_OWNER` at line 62:14, outside T514q scope).
- `python tools/ci_hosted.py --check` → exited 1 solely due to pre-existing `tests/ci-hosted.list` timing check (`opt/optir_verify_bounds/strict_probe_static_summary.test was recorded at 132 s (> 120 s)`, outside T514q `paths:`).
- `python tools/archcheck.py` → `271 files scanned, 0 violations` (exit 0).
- `python .claude/skills/axiom-tasks/scripts/harness_check.py` → `HARNESS OK` (exit 0).
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T514q` → verified clean (exit 0).

## Spec deviations
none

## Follow-ups
- Pre-existing HEAD failure in `tests/run/concurrency/disjoint/disjoint_struct_fields_and_slices.ax:62:14` (`AX_CAP_OUTLIVES_OWNER`), which causes `tests/link/dll/gnu_ld_run.test` to report 1/1359 failure.
- Pre-existing `tests/ci-hosted.list` timing budget warning for `opt/optir_verify_bounds/strict_probe_static_summary.test` (recorded at 132 s > 120 s) causing `python tools/ci_hosted.py --check` to exit 1.

STATUS: COMPLETE round=0
