# T599d — QA gate

## Files changed
- tests/run/char_zero/qa_literal_values.ax

## Round 0

### Checks
- `taskctl changes T599d`: no REFUSED line. Commit set: the two reports, `compiler/mir/builder.ax`, `tests/run/char_zero/{char_zero,qa_literal_values}.ax`.
- `build-snap-T599d/build/axiomc2.exe` (sha256 423197b2a22bef3a...): all 342 source hashes in its `.inputs.json` match the snapshot sources; no rebuild needed. Fixed point is from the engineer's `build_axiomc.py` run.
- Code review: the deleted second readings only differ from the decoded value when the decoded value is 0; token copies (`copy_token_into`, `hir_copy_token`, `tc_fold_neg_literal`) keep `char_val`, `int_val`, `str_len`; compiler-built literals (`dg_u32`, `make_int_literal`, attribute literal) do not rely on the old re-reading.
- Added `tests/run/char_zero/qa_literal_values.ax` (expected output computed in Python: u128/i128 limits and values with zero low 64 bits, all bases, patterns, ranges, const/static, char and byte escapes, integer literals in float context, float literals, derive, comptime). New compiler: interp, -O0, -O1 match. HEAD builder (`build-snap-T651f/build/axiomc2.exe`, read-only) fails on `'\x00'`, `'\u{0}'`, `'\u{000000}'` and a comptime `'\u{0}'` (117/120 instead of 0). No literal was found for which the old second reading was right and the decoded value wrong. `@at` addresses and enum discriminants were not tested at run time (the former needs a fixed valid address; `Name = value` does not parse).
- `inspect --emit=mir`, old against new, 1882 files (tests/run, tests/diff, std, examples): 1823 identical with exit 0, 6 differ: the 2 `char_zero` tests (expected) and 4 `tests/run/async` files. Each of the 4 differs from itself over 5 runs of one compiler (type#N numbers); after normalising `type#N` old and new MIR are equal, and exit code, stdout and stderr of interp, -O0 and -O1 are equal. No difference remains.
- Native evidence: with the first expected value in the snapshot's `char_zero.ax` changed from 0 to 1, `axtest` reports FAIL for it (file restored afterwards); the old compiler also fails the new test natively at -O1.
- Task gate: below. Log `_workspaces/artifacts/T599d/gate-qa.log`.

### Findings
None.

Note (not blocking, already in the engineer's report): `compiler/backend/session.ax` `backend_eval_const_int` still re-reads the source text for a `TOK_INT` with `int_val == 0`; candidate follow-up.

### taskgate T599d (`tools/taskgate.py`), compiler `D:/projects/compiler/new lang/build-snap-T599d/build/axiomc2.exe`

- root `D:/projects/compiler/new lang/build-snap-T599d`, HEAD `c70596a00997`, compiler `D:/projects/compiler/new lang/build-snap-T599d/build/axiomc2.exe`, `-j 2` (explicit upper bound)
- memory budget 6.3 GB (0.8 x 7.9 GB available at start); peak reserved 1.7 GB, max 2 tests in flight, 0 oversize test(s) ran alone
- change set: 5 file(s) (working tree of build-snap-T599d vs HEAD)
  - `_workspaces/reports/T599d-qa.md`
  - `_workspaces/reports/T599d-report.md`
  - `compiler/mir/builder.ax`
  - `tests/run/char_zero/char_zero.ax`
  - `tests/run/char_zero/qa_literal_values.ax`
- planned: 502 ids (own 2, affected 466, smoke 38; deduplicated), 17 under selfhost/; ETA <= 17m32s at -j 2 (history for 501 of 502 ids)
- wall time: 1264.6 s (axtest 1164.9 s)

| part | ids | results | PASS | FAIL | SKIP | XFAIL | CACHED |
|---|---|---|---|---|---|---|---|
| own | 2 | 6 | 6 | 0 | 0 | 0 | 0 |
| affected | 466 | 876 | 874 | 0 | 2 | 0 | 0 |
| smoke | 38 | 61 | 61 | 0 | 0 | 0 | 0 |
| **total (dedup)** | 502 | 935 | 933 | 0 | 2 | 0 | 0 |

Skipped (2):
- requires axiom0-internal (excluded for this compiler): `mir/build/ice_unhandled.test` [], `selfhost/drop/drop_oracle.test` []

Counts per group:

| group | ids | failing | parts |
|---|---|---|---|
| abi | 1 | 0 | smoke |
| build | 2 | 0 | affected, smoke |
| build_native | 1 | 0 | smoke |
| conformance | 28 | 0 | affected, smoke |
| diff | 2 | 0 | smoke |
| driver | 1 | 0 | smoke |
| encode | 1 | 0 | smoke |
| examples | 1 | 0 | smoke |
| ffi | 1 | 0 | smoke |
| fmt | 1 | 0 | smoke |
| fuzz | 1 | 0 | smoke |
| hir | 1 | 0 | smoke |
| inspect | 1 | 0 | smoke |
| lex | 1 | 0 | smoke |
| link | 1 | 0 | smoke |
| link2 | 1 | 0 | smoke |
| lir | 1 | 0 | smoke |
| mc | 1 | 0 | smoke |
| mir | 171 | 0 | affected, smoke |
| modules | 1 | 0 | smoke |
| obj | 1 | 0 | smoke |
| opt | 2 | 0 | affected, smoke |
| opt2 | 1 | 0 | smoke |
| parse | 1 | 0 | smoke |
| perf | 1 | 0 | smoke |
| programs | 1 | 0 | smoke |
| resolve | 1 | 0 | smoke |
| run | 193 | 0 | affected, own, smoke |
| selfhost | 17 | 0 | affected, smoke |
| std | 1 | 0 | smoke |
| tools | 1 | 0 | smoke |
| typeck | 1 | 0 | smoke |
| ui | 32 | 0 | affected, smoke |
| unit | 1 | 0 | smoke |
| verify | 29 | 0 | affected, smoke |

Affected-set derivation (rule per id; rules in `tools/axtest_affected.py`):

- `build/stage1_bundle/stub_mechanism.test` <- test: cache-inputs: compiler names compiler/mir/builder.ax
- `conformance/p13/e13_1_unsafe_ffi_addr/ffi_native_abi_and_callbacks.ax` <- compiler: map compiler/mir -> tests/conformance/p13/e13_1_unsafe_ffi_addr (compiler/mir/builder.ax)
- `conformance/p13/e13_1_unsafe_ffi_addr/ffi_oracle_extern_rejected.ax` <- compiler: map compiler/mir -> tests/conformance/p13/e13_1_unsafe_ffi_addr (compiler/mir/builder.ax)
- `conformance/p13/e13_1_unsafe_ffi_addr/provenance_and_raw_cap_ok.ax` <- compiler: map compiler/mir -> tests/conformance/p13/e13_1_unsafe_ffi_addr (compiler/mir/builder.ax)
- `conformance/p13/e13_1_unsafe_ffi_addr/qa_req_owner_008_extern_fn_addr_native.ax` <- compiler: map compiler/mir -> tests/conformance/p13/e13_1_unsafe_ffi_addr (compiler/mir/builder.ax)
- `conformance/p13/e13_1_unsafe_ffi_addr/qa_req_owner_008_places_and_raw_ptr_diff.ax` <- compiler: map compiler/mir -> tests/conformance/p13/e13_1_unsafe_ffi_addr (compiler/mir/builder.ax)
- `conformance/p13/e13_1_unsafe_ffi_addr/repr_c_and_transparent_layout.ax` <- compiler: map compiler/mir -> tests/conformance/p13/e13_1_unsafe_ffi_addr (compiler/mir/builder.ax)
- `conformance/p13/e13_1_unsafe_ffi_addr/req_owner_008_dynamic_addr_fn.ax` <- compiler: map compiler/mir -> tests/conformance/p13/e13_1_unsafe_ffi_addr (compiler/mir/builder.ax)
- `conformance/p13/e13_1_unsafe_ffi_addr/req_owner_008_dynamic_addr_static_and_let.ax` <- compiler: map compiler/mir -> tests/conformance/p13/e13_1_unsafe_ffi_addr (compiler/mir/builder.ax)
- `conformance/p13/e13_1_unsafe_ffi_addr/req_owner_008_fn_and_static_addr.ax` <- compiler: map compiler/mir -> tests/conformance/p13/e13_1_unsafe_ffi_addr (compiler/mir/builder.ax)
- `conformance/p13/e13_1_unsafe_ffi_addr/req_owner_008_let_overlay_no_init.ax` <- compiler: map compiler/mir -> tests/conformance/p13/e13_1_unsafe_ffi_addr (compiler/mir/builder.ax)
- `conformance/p13/e13_1_unsafe_ffi_addr/ub_01_forged_provenance.ax` <- compiler: map compiler/mir -> tests/conformance/p13/e13_1_unsafe_ffi_addr (compiler/mir/builder.ax)
- `conformance/p13/e13_1_unsafe_ffi_addr/ub_02_out_of_bounds_ptr.ax` <- compiler: map compiler/mir -> tests/conformance/p13/e13_1_unsafe_ffi_addr (compiler/mir/builder.ax)
- `conformance/p13/e13_1_unsafe_ffi_addr/ub_03_misaligned_access.ax` <- compiler: map compiler/mir -> tests/conformance/p13/e13_1_unsafe_ffi_addr (compiler/mir/builder.ax)
- `conformance/p13/e13_1_unsafe_ffi_addr/ub_06_mut_view_raw_read.ax` <- compiler: map compiler/mir -> tests/conformance/p13/e13_1_unsafe_ffi_addr (compiler/mir/builder.ax)
- `conformance/p13/e13_1_unsafe_ffi_addr/ub_06_view_raw_write.ax` <- compiler: map compiler/mir -> tests/conformance/p13/e13_1_unsafe_ffi_addr (compiler/mir/builder.ax)
- `conformance/p13/e13_1_unsafe_ffi_addr/ub_07_write_readonly.ax` <- compiler: map compiler/mir -> tests/conformance/p13/e13_1_unsafe_ffi_addr (compiler/mir/builder.ax)
- `conformance/p13/e13_1_unsafe_ffi_addr/ub_08_dynamic_addr_misaligned.ax` <- compiler: map compiler/mir -> tests/conformance/p13/e13_1_unsafe_ffi_addr (compiler/mir/builder.ax)
- `conformance/p13/e13_1_unsafe_ffi_addr/ui_addr_misaligned_and_layout.ax` <- compiler: map compiler/mir -> tests/conformance/p13/e13_1_unsafe_ffi_addr (compiler/mir/builder.ax)
- `conformance/p13/e13_1_unsafe_ffi_addr/ui_cap_conflict_in_unsafe.ax` <- compiler: map compiler/mir -> tests/conformance/p13/e13_1_unsafe_ffi_addr (compiler/mir/builder.ax)
- `conformance/p13/e13_1_unsafe_ffi_addr/ui_raw_ptr_and_fn_typeck_negative.ax` <- compiler: map compiler/mir -> tests/conformance/p13/e13_1_unsafe_ffi_addr (compiler/mir/builder.ax)
- `conformance/p13/e13_1_unsafe_ffi_addr/ui_req_owner_008_addr_needs_unsafe.ax` <- compiler: map compiler/mir -> tests/conformance/p13/e13_1_unsafe_ffi_addr (compiler/mir/builder.ax)
- `conformance/p13/e13_1_unsafe_ffi_addr/ui_req_owner_008_addr_negative.ax` <- compiler: map compiler/mir -> tests/conformance/p13/e13_1_unsafe_ffi_addr (compiler/mir/builder.ax)
- `conformance/p13/e13_1_unsafe_ffi_addr/ui_unsafe_fnptr_coercion_direction.ax` <- compiler: map compiler/mir -> tests/conformance/p13/e13_1_unsafe_ffi_addr (compiler/mir/builder.ax)
- `conformance/p13/e13_1_unsafe_ffi_addr/ui_unsafe_ops_rejected.ax` <- compiler: map compiler/mir -> tests/conformance/p13/e13_1_unsafe_ffi_addr (compiler/mir/builder.ax)
- `conformance/p13/e13_1_unsafe_ffi_addr/ui_unsafe_trait_missing.ax` <- compiler: map compiler/mir -> tests/conformance/p13/e13_1_unsafe_ffi_addr (compiler/mir/builder.ax)
- `conformance/p13/e13_1_unsafe_ffi_addr/ui_unsafe_trait_unnecessary.ax` <- compiler: map compiler/mir -> tests/conformance/p13/e13_1_unsafe_ffi_addr (compiler/mir/builder.ax)
- `conformance/p13/e13_1_unsafe_ffi_addr/unsafe_boundary_positive.ax` <- compiler: map compiler/mir -> tests/conformance/p13/e13_1_unsafe_ffi_addr (compiler/mir/builder.ax)
- `mir/async/async_cancellation_drop.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/async/async_lower_basic.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/async/async_lower_multistep.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/atomics/atomic_ops_mir.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/atomics/atomic_opt_preserved.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/atomics/atomic_roundtrip.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/atomics/qa_atomic_bool_ptr_mir.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/build/bitnot.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/build/calls.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/build/div_assert.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/build/first_mir.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/build/ice_unhandled.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/build/mul_assert.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/build/qa_eval_order.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/build/shift_assert.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/build/short_circuit.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/build/unary_neg_assert.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/complex.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/comptime/comptime_fn_drop.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/concurrency/happens_before_sync_run.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/concurrency/qa_rmw_cmpxchg_barrier_preserved.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/concurrency/send_share_zero_cost_erasure.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/concurrency/sync_barrier_o0_baseline.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/concurrency/sync_barrier_opt_preserved.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/derive/derive_mir_verify.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/derive_bodies/enum_eq.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/exhaustive.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/extra_qa.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/float_interp/casts.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/float_interp/compare.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/float_interp/f32_arith.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/float_interp/f64_arith.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/float_interp/nan_canonical.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/float_interp/owner007_exec.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/float_interp/qa_adversarial.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/float_intrinsics/emit_mir.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/float_intrinsics/oracle_vectors.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/float_intrinsics/qa_adversarial.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/float_intrinsics/reg_pressure.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/float_intrinsics/reg_pressure_o2.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/float_intrinsics/specials_snan_bits.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/float_intrinsics/specials_snan_o2.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/float_intrinsics/verify_floatbits_bad_width.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/float_intrinsics/verify_floatbits_bad_width_f64_u32.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/float_intrinsics/verify_floatbits_signed_int.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/float_intrinsics/verify_unop_non_float.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/float_mixed/float_ops.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/float_mixed/float_ops_verify.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/float_mixed/lex_exponent_neg.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/float_mixed/lex_exponent_pos.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/float_mixed/literal_rounding.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/float_mixed/patterns_abcd.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/float_mixed/patterns_abcd_verify.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/float_mixed/qa_exp_sign.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/float_mixed/qa_exp_sign_edges.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/float_mixed/qa_ops_matrix.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/float_mixed/qa_ops_matrix_verify.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/float_mixed/qa_verify_cmp_f64_f32.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/float_mixed/qa_verify_dest_f32.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/float_mixed/qa_verify_int_plus_float.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/float_mixed/qa_verify_inttoint_on_float.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/float_mixed/qa_verify_overflows_float.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/float_mixed/qa_verify_shl_float.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/float_mixed/verify_bad_cast_kind_neg.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/float_mixed/verify_float_bitand_neg.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/float_mixed/verify_float_ok.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/float_mixed/verify_float_ok_emit.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/float_mixed/verify_mixed_binop_neg.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/int128/int128_and_sat_mir.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/int128/int128_const_overflow_10e40_check.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/int128/int128_const_overflow_10e40_emit.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/int128/int128_const_overflow_pow128_check.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/int128/int128_const_overflow_pow128_emit.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/int128/int128_const_roundtrip.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/int128/int128_const_roundtrip_check.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/int128/qa_round1_mir.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/int128/qa_round2_const_check.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/int128/saturating_const_bool_neg.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/int128/saturating_const_int_bool_rhs_neg.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/int128/saturating_non_int_neg.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/int128/saturating_roundtrip.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/int128/shift_i8_rhs.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/int128/shift_i8_rhs_check.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/intrinsics/assert_panic.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/intrinsics/qa_mixed_materialize_and_signed_rotate.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/intrinsics/rotate_u8.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/intrinsics/wrapping_ops.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/multiversion/multiversion_adversarial.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/multiversion/multiversion_mir_lir.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/roundtrip.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd/emit_mir.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd/qa_bad_bitcast_mask_src.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd/qa_bad_insert_index_eq_n.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd/qa_bad_reduce_maskall_vector_src.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd/qa_bad_select_mask_lanes.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd/qa_bad_shuffle_operand_elem.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd/qa_ok_widen_shuffle_mask_reduce.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd/verify_bad_bitcast_size.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd/verify_bad_cmp_dest.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd/verify_bad_extract_index.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd/verify_bad_float_bitand.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd/verify_bad_insert_value.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd/verify_bad_lane_mismatch.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd/verify_bad_operand_types.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd/verify_bad_reduce_dest.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd/verify_bad_shuffle_count.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd/verify_bad_shuffle_index.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd/verify_bad_splat_elem.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd/verify_bad_vector_local.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd/verify_each.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd/verify_each_o1.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd/verify_ok.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/aggregates.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/bitcast.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/const_items.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/const_items_neg.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/float_cast.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/float_lanes_f32.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/float_lanes_f64.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/int_cast.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/int_lanes_i16.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/int_lanes_i32.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/int_lanes_i64.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/int_lanes_i8.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/int_lanes_isize.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/int_lanes_u16.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/int_lanes_u32.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/int_lanes_u64.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/int_lanes_u8.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/int_lanes_usize.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/lane_counts.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/mask_lanes.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/mem_masked.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/qa_kernel_i16.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/qa_kernel_i8.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/qa_kernel_u8.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/qa_mem_edges.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/trap_abs_min.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/trap_add_overflow_i32.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/trap_add_overflow_u8.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/trap_div_min_neg1.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/trap_div_zero.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/trap_lane_extract_dynamic_oob.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/trap_lane_insert_dynamic_oob.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/trap_mem_gather_active_oob.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/trap_mem_load_active_oob.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/trap_mem_load_offset_overflow.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/trap_mem_load_offset_past_end.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/trap_mem_scatter_active_oob.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/trap_mem_store_active_oob.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/trap_mul_overflow_i64.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/trap_mul_overflow_u64.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/trap_neg_min.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/trap_precedence_div_zero_before_overflow.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/trap_precedence_overflow_before_div_zero.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/trap_reduce_add_checked.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/trap_rem_min_neg1.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/trap_rem_zero_u32.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/trap_shl_count_eq_bits.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/trap_shr_count_negative.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/trap_sub_overflow_i8.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/simd_interp/trap_sub_underflow_u16.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/specialize/qa_fold_golden.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/specialize/spec_barriers.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/specialize/spec_branch_fold.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/unsafe/addr_intrinsics.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/unsafe/fixed_addr.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/unsafe/qa_t501_parity_edge_cases.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/unsafe/run_addr_intrinsics.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/unsafe/run_fixed_addr_dynamic.ax` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `mir/wrapping_roundtrip.test` <- compiler: map compiler/mir -> tests/mir (compiler/mir/builder.ax)
- `opt/inline_target_features/inline_target_features.test` <- test: cache-inputs: compiler/mir/builder.ax names compiler/mir/builder.ax
- `run/char_zero/char_zero.ax` <- exact: dependency tests/run/char_zero/char_zero.ax (+1 more)
- `run/char_zero/qa_literal_values.ax` <- test: changed test file
- `run/closure/capture_modes.ax` <- compiler: map compiler/mir -> tests/run/closure (compiler/mir/builder.ax)
- `run/closure/closure_types.ax` <- compiler: map compiler/mir -> tests/run/closure (compiler/mir/builder.ax)
- `run/closure/fn_pointers.ax` <- compiler: map compiler/mir -> tests/run/closure (compiler/mir/builder.ax)
- `run/closure/fn_traits.ax` <- compiler: map compiler/mir -> tests/run/closure (compiler/mir/builder.ax)
- `run/closure/generic_fns.ax` <- compiler: map compiler/mir -> tests/run/closure (compiler/mir/builder.ax)
- `run/closure/qa_fn_ptr_args.ax` <- compiler: map compiler/mir -> tests/run/closure (compiler/mir/builder.ax)
- `run/closure/qa_mixed_captures.ax` <- compiler: map compiler/mir -> tests/run/closure (compiler/mir/builder.ax)
- `run/closure/qa_move_capture.ax` <- compiler: map compiler/mir -> tests/run/closure (compiler/mir/builder.ax)
- `run/closure/syntax.ax` <- compiler: map compiler/mir -> tests/run/closure (compiler/mir/builder.ax)
- `run/drop/001.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/002.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/003.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/004_field_wise.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/005_explicit.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/005_partial_move.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/006_conditional_reassignment.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/arena_implicit_drop.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/array_elem_assign_drop.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/assign_through_view_method.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/early_return_scalar.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/field_assign_drop.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/field_assign_loop_return.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/generic_pointer_drop.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/loop_break_scalar.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/moved_scalar_not_dropped.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/nested_scalar_outer.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/pointer_field_drop.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/qa_array_drop.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/qa_block_scope_drop.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/qa_cf_cleanup.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/qa_cf_continue.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/qa_cf_nested_return.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/qa_conditional_drop.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/qa_conditional_drop_false.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/qa_copy_drop.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/qa_drop_nested_blocks.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/qa_drop_nested_struct.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/qa_drop_order.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/qa_empty_test.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/qa_explicit_field.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/qa_explicit_multiple.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/qa_explicit_temp.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/qa_loop_break.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/qa_param_drop.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/qa_t141_aggregates.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/qa_t141_conditional_move.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/qa_t141_field_read_then_move.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/qa_t141_r1_assign_places.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/qa_t141_r1_assign_through_view.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/qa_t141_r2_view_loop_raw_field.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/qa_t141_reassign_after_move_loop.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/qa_t141_reassign_eval_order.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/qa_t141_reassign_transform.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/qa_temp_drop.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/qa_temp_drop2.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/qa_temp_drop3.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/qa_temp_drop_chained.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/qa_temp_drop_early_return.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/qa_temp_drop_loop.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/reassign_scalar_drop.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/drop/scalar_field_drop.ax` <- compiler: map compiler/mir -> tests/run/drop (compiler/mir/builder.ax)
- `run/unsafe/addr_native/dynamic_base_offset.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/addr_native/dynamic_fn/const_expr_fn.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/addr_native/dynamic_fn/fn_addr_relative_fn.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/addr_native/dynamic_fn/qa_fnptr_passed_to_callee.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/addr_native/dynamic_fn/qa_image_tail_placed_fn.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/addr_native/dynamic_fn/qa_many_const_placed.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/addr_native/dynamic_fn/qa_many_placed_call_sites.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/addr_native/dynamic_fn/qa_seventeen_in_image_placed.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/addr_native/dynamic_fn/qa_t501d_ptr_roundtrip.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/addr_native/dynamic_fn/static_addr_fn_ptr_call.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/addr_native/dynamic_fn/static_addr_fn_ptr_identity.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/addr_native/fixed_pages.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/addr_native/fn_addr_placed_call.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/addr_native/local_addr_stack.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/addr_native/overlay_shared.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/addr_native/qa_freestanding_direct.test` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/addr_native/qa_overlay_loop.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/addr_native/qa_page_block_edges.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/addr_native/qa_placement_init.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/addr_native/qa_text_overlay_intact.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/addr_native/static_const_addr.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/addr_native/static_const_placed_fn/aggregate_static_tables.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/addr_native/static_const_placed_fn/scalar_and_aggregate_const.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/addr_native/static_const_placed_fn/scalar_static_and_mut.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/addr_native/static_const_placed_fn/table_only_placed_fn.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/fnptr_coercion/addr_fn_static_addr_base.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/fnptr_coercion/qa_fnptr_generic_extern.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/fnptr_coercion/qa_static_addr_overlay_static.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/fnptr_coercion/safe_to_unsafe_fnptr.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/item_dynamic_addr_inside_object.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/item_dynamic_addr_outside_object.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/ok_init_tracking.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/ok_padding_array_of_structs.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/ok_padding_nested_struct.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/ok_provenance_roundtrip.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/pin_item_dynamic_addr_invalid_fixed_addr.test` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/pin_ub_kind_dangling_or_freed.test` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/pin_ub_kind_invalid_fixed_addr.test` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/pin_ub_kind_invalid_provenance.test` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/pin_ub_kind_misaligned_access.test` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/pin_ub_kind_null_deref.test` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/pin_ub_kind_out_of_bounds.test` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/pin_ub_kind_overlapping_copy.test` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/pin_ub_kind_uninitialized_read.test` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/pin_ub_kind_write_to_readonly.test` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/qa_item_dynamic_addr_chain.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/qa_item_dynamic_addr_misaligned.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/qa_item_dynamic_addr_null.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/qa_item_dynamic_addr_threads.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/qa_ok_enum_payload_copy.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/qa_ok_fieldwise_array_struct.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/qa_ok_padding_load.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/qa_ok_padding_ptr_copy.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/qa_ok_padding_store.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/qa_ok_realloc_growth_padded_copy.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/qa_ok_realloc_shrink_int_roundtrip.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/qa_ok_static_mut_raw_write.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/qa_ok_tuple_wrapper_padded.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/qa_pin_ub_kind_data_race.test` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/qa_pin_ub_kind_json_uninit_high_half.test` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/qa_pin_ub_kind_uninit_array_second_field.test` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/qa_pin_ub_kind_uninit_copy_source_field.test` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/qa_ub_data_race.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/qa_ub_uninit_array_second_field.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/qa_ub_uninit_copy_source_field.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/qa_ub_uninit_padding_byte_after_copy.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/qa_ub_uninit_struct_high_half.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/roundtrip_dynamic_base_offset.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/roundtrip_fn_addr.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/roundtrip_local_addr.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/roundtrip_overlay_shared.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/roundtrip_static_const_addr.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/ub_double_free.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/ub_fixed_addr_misaligned.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/ub_fixed_addr_null.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/ub_fixed_addr_overlap.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/ub_forged_fn_code.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/ub_forged_literal.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/ub_forged_neighbor.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/ub_null_deref.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/ub_oob_load_one_past_end.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/ub_oob_ptr_arith.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/ub_oob_store_heap.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/ub_overlapping_copy.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/ub_uaf_heap.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/ub_uaf_realloc_stale.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/ub_uaf_stack_escape.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/ub_unaligned_load.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/ub_unaligned_store.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/ub_uninit_after_realloc.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/ub_uninit_nested_field.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/ub_uninit_read_heap.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/ub_uninit_read_partial.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub/ub_write_readonly_const.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub_alias/ok_after_last_use.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub_alias/ok_derived_from_mut_view.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub_alias/ok_disjoint_and_reassigned.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub_alias/ok_raw_read_under_view.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub_alias/ok_unsafecell_subregion.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub_alias/pin_ub_kind_qa_ub_callee_raw_write_via_struct_ptr.test` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub_alias/pin_ub_kind_qa_ub_mut_view_array_middle_read.test` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub_alias/pin_ub_kind_qa_ub_mut_view_other_derived.test` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub_alias/pin_ub_kind_qa_ub_view_ptr_copy_dst.test` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub_alias/pin_ub_kind_ub_mut_view_raw_read.test` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub_alias/pin_ub_kind_ub_mut_view_raw_write.test` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub_alias/pin_ub_kind_ub_view_loop_reuse.test` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub_alias/pin_ub_kind_ub_view_ptr_write_bytes.test` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub_alias/pin_ub_kind_ub_view_raw_write.test` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub_alias/qa_ok_generic_fn.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub_alias/qa_ok_nested_subfield_disjoint_elems.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub_alias/qa_ok_nll_branch_loop_return.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub_alias/qa_ok_option_match_bound_view.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub_alias/qa_ok_reborrow_to_callees.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub_alias/qa_ok_slice_views_disjoint.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub_alias/qa_ok_struct_holding_view.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub_alias/qa_ub_callee_raw_write_via_struct_ptr.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub_alias/qa_ub_mut_view_array_middle_read.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub_alias/qa_ub_mut_view_other_derived.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub_alias/qa_ub_view_ptr_copy_dst.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub_alias/ub_mut_view_raw_read.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub_alias/ub_mut_view_raw_write.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub_alias/ub_view_loop_reuse.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub_alias/ub_view_ptr_write_bytes.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub_alias/ub_view_raw_write.ax` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub_compiler_sites/broad_alloc_deref_scan.test` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub_compiler_sites/broad_alloc_deref_selfcheck.test` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub_compiler_sites/detector_catches_planted_pattern.test` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `run/unsafe/oracle_ub_compiler_sites/no_typed_load_of_fresh_alloc.test` <- compiler: map compiler/mir -> tests/run/unsafe (compiler/mir/builder.ax)
- `selfhost/backend/bundles_current.test` <- compiler: generator check of a bundle embedding compiler.mir.builder
- `selfhost/driver/bundles_current.test` <- compiler: generator check of a bundle embedding compiler.mir.builder
- `selfhost/drop/bundles_current.test` <- compiler: map compiler/mir -> tests/selfhost/drop (compiler/mir/builder.ax) (+1 more)
- `selfhost/drop/drop_oracle.test` <- compiler: map compiler/mir -> tests/selfhost/drop (compiler/mir/builder.ax) (+1 more)
- `selfhost/drop/qa_drop_all.ax` <- compiler: map compiler/mir -> tests/selfhost/drop (compiler/mir/builder.ax) (+1 more)
- `selfhost/drop/qa_hermetic_prelude_invariants.test` <- compiler: map compiler/mir -> tests/selfhost/drop (compiler/mir/builder.ax)
- `selfhost/interp/bundles_current.test` <- compiler: generator check of a bundle embedding compiler.mir.builder
- `selfhost/interp_opt/bundles_current.test` <- compiler: generator check of a bundle embedding compiler.mir.builder
- `selfhost/lir/bundles_current.test` <- compiler: generator check of a bundle embedding compiler.mir.builder
- ... 66 more ids (JSON `affected.ids`)
- no-op (select nothing): `_workspaces/reports/T599d-qa.md`, `_workspaces/reports/T599d-report.md`
- unmatched changed files: none
- deferred to the periodic full run (14 ids, list in JSON `affected.deferred`): `selfhost/backend/qa_backend_interp.ax`, `selfhost/backend/qa_backend_native.ax`, `selfhost/driver/qa_driver_full_interp.ax`, `selfhost/driver/qa_driver_full_native.ax`, `selfhost/interp/qa_interp_all.ax`, `selfhost/interp_opt/qa_interp_opt_interp.ax`, `selfhost/interp_opt/qa_interp_opt_native.ax`, `selfhost/lir/qa_lir_from_ax.ax`, `selfhost/obj_link_driver/qa_obj_link_driver_diff.ax`, `selfhost/obj_link_driver/qa_obj_link_driver_smoke.ax`, `selfhost/opt/qa_opt_pipeline.ax`, `selfhost/own_mir_verify/qa_own_mir_diff_interp.ax`, `selfhost/own_mir_verify/qa_own_mir_diff_native.ax`, `selfhost/verify/qa_verify_pipeline.ax`

Smoke: seed=4290950625, always `run/str/hello.ax`, `ui/typeck/type_unknown.ax`, `diff/002-arithmetic.ax`; picks abi=`abi/win64_float/native_abi_calls.test`, build=`build/low_memory/low_memory_per_module.test`, build_native=`build_native/stress_4096_jumps.ax`, conformance=`conformance/p7/0017_generic_001_identity.ax`, diff=`diff/001-return.ax`, driver=`driver/no_args.test`, encode=`encode/axiom/qa_encode_reloc_and_sym.ax`, examples=`examples/grep.test`, ffi=`ffi/win64_abi_oracle/win64_layout_offsetof.test`, fmt=`fmt/if_comptime/if_comptime.test`, fuzz=`fuzz/qa_seed_test.ax`, hir=`hir/basic.ax`, inspect=`inspect/async_layout.test`, lex=`lex/L13_underscore.ax`, link=`link/objdump_validate.test`, link2=`link2/multi_mod_pkg`, lir=`lir/div.test`, mc=`mc/regalloc/fixed_regs_o2.ax`, mir=`mir/build/first_mir.ax`, modules=`modules/nested`, obj=`obj/determinism/string_symbols.test`, opt=`opt/const_fold_run.ax`, opt2=`opt2/inline_scc_and_attributes.ax`, parse=`parse/async/async_fn_and_await.ax`, perf=`perf/loop.ax`, programs=`programs/word_count.ax`, resolve=`resolve/R01_basic.ax`, run=`run/numeric/qa_div_zero.ax`, selfhost=`selfhost/intrinsics/qa_intrinsic_seams.ax`, std=`std/core/qa_driver_std_discovery.ax`, tools=`tools/build_axiomc_fallback/seed_works.test`, typeck=`typeck/async/await_outside_async_neg.ax`, ui=`ui/typeck/type_return.ax`, unit=`unit/kernel/hash_vectors_current.test`, verify=`verify/bad_target.test`

Cache: CACHED 0, miss 209, uncacheable 293, stored 194, dep_source exact, verification sample seed=None n=0 of 0 hits, mismatch none, rejected {}, producer snapshot
WEAK-NATIVE: 18 in the run; 0 in the task's own/changed tests
Baseline (`D:\projects\compiler\new lang\build-snap-T599d\_workspaces\baseline-failures.txt`): BASELINE OK
Failing ids: none
archcheck: clean (exit 0) archcheck: 292 files scanned, 0 violations
smoke-check (tests/smoke.list): OK; est. worst-case draw 162 s
memgate: PASS (exit 0, 22.3 s, milestone M2)

### memgate (`tools/memgate.py`, corpus small, milestone M2)

| workload | arenas MiB (vs baseline) | heap_peak MiB | rss MB (vs baseline) | cap | status |
|---|---|---|---|---|---|
| b1_hello_O0 | 0.13 (+1.6 %) | 0.85 (+0.1 %) | 11.4 (-0.9 %) | rss_mb<=32 | PASS |
| b1_hello_O1 | 0.13 (+1.6 %) | 0.85 (+0.1 %) | 11.6 (-0.9 %) | rss_mb<=32 | PASS |
| b2_json_fmt_O1 | 13.42 (+0.7 %) | 24.94 (+1.5 %) | 39.1 (+1.3 %) | rss_mb<=64 | PASS |
| b3_intrinsic_ops_O1 | 17.63 (+0.2 %) | 45.74 (+0.0 %) | 59.0 (+0.0 %) | rss_mb<=128 | PASS |
| b4_gen_large_O1 | 8.34 (+1.5 %) | 27.07 (+0.5 %) | 60.8 (+0.8 %) | rss_mb<=192 | PASS |

MEMGATE PASS (5 workload(s))

axtest: `TOTAL 935 PASS 933 FAIL 0 SKIP 2 XFAIL 0` (exit 0)

VERDICT: PASS round=0
