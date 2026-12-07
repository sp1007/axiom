# T472 Implementation Report

STATUS: COMPLETE round=0

## Summary
Implemented full x86-64 SSE2 baseline 128-bit `Vec128` and `Mask` instruction selection, register allocation/frame spilling, and binary encoding in `compiler/target/x64/{isel.ax,frame.ax,mod.ax}`, plus SIMD LIR lowering/trap/slice-reborrow fixes in `compiler/lir/builder.ax`. Stripped all `// native-after: T472` markers across `tests/mir/simd_interp/`, `tests/opt/simd_const/`, `tests/std/simd/`, and `tests/std/tensor_matrix/` so every suite executes natively (`WEAK-NATIVE 0`), and added 4 comprehensive SSE2 native test files under `tests/run/simd/sse2_native/`.

## Key Changes
1. **x64 Machine IR & Instruction Selection (`compiler/target/x64/isel.ax`, `compiler/target/x64/mod.ax`)**:
   - Added 14 SSE2 vector MI opcodes (`X64_MI_VEC_LOAD = 100u32` .. `X64_MI_VEC_MEM_MASKED = 113u32`) and re-exported them in `mod.ax`.
   - Mapped `TY_VECTOR` and `TY_MASK` to `REG_CLASS_VEC128` in `x64_reg_class_for_kind`.
   - Implemented `isel_lower_vec_inst`, `mi_push_vec_opcode_name`, and wired `lir_kind_is_vector` into `x64_isel_raw_in_arena`, `isel_opt_lower_inst`, `isel_opt_pass1_defs_and_uses`, and `isel_opt_pass2_slots`.
2. **x64 Frame Layout, Regalloc & SSE2 Binary Encoding (`compiler/target/x64/frame.ax`)**:
   - Wired `lir_kind_is_vector`, `REG_CLASS_VEC128`, 16-byte/16-aligned spill slots, and `mi_is_vec_opcode` / `mi_vec_def_mask` / `mi_vec_use_mask` into liveness, regalloc, baseline frame layout, and peephole.
   - Implemented `x64_encode_mi_vec_inst` and `x64_encode_mi_vec_mem_masked` using existing `encode.ax` helpers for aligned/unaligned/streaming loads & stores, prefetches, splat, extract/insert (with proper 32-bit `MOVSXD` sign extension), packed integer wrapping/saturating/min/max/shifts/bitwise/comparisons, IEEE-754 float arithmetic/sqrt/min/max/round/fma/cmp, mask `0x00`/`0x01` canonical representation + `VSELECT` + `VBITMASK`, widening/same-width shuffles, horizontal reductions, and masked/gather/scatter memory ops.
3. **SIMD LIR Lowering & Slice Reborrow (`compiler/lir/builder.ax`)**:
   - Added exact trap precedence (`division by zero` before `arithmetic overflow`), checked shift bounds (`"shift amount out of range"`), integer `VNEG`/`VABS` `T.MIN` traps, branchless `SIMD_VOP_SAT_MUL`, multi-chunk `VCMP`/`VSELECT`/`VREDUCE`, cross-width `VCAST`, dynamic `VEXTRACT`/`VINSERT` bounds checks, `lb_check_masked_mem_bounds` active-lane bounds checks, `VSHUFFLE` input chunk lane propagation, and trailing `MIR_PROJ_DEREF` stripping for `mut_view(*slice)`/`view(*slice)` length loads.
4. **Tests**:
   - Removed all `// native-after: T472` markers in `tests/mir/simd_interp/` (via `gen_simd_interp.py` + regeneration), `tests/opt/simd_const/`, `tests/std/simd/`, and `tests/std/tensor_matrix/`.
   - Added 4 SSE2 native test suites in `tests/run/simd/sse2_native/`.

## Verification
- **Stage 3 Self-Host Build (`build-T472`)**:
  - `python tools/build_axiomc.py --out build-T472 --stage 3`
  - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 9a00158d25da8ed00f1a22f70e9c3fd5d616abce720648493f3d72694cc9931e (10711040 bytes)`
  - `STAGE0-GUARD OK: axiomc1 and B produced byte-identical .exe on 6 smoke program(s) (O1, incl. Xin chào thế giới)`
- **Targeted `axtest.py` (`build-T472/axiomc2.exe`, `--no-cache`)**:
  - `run/simd/sse2_native std/simd std/tensor_matrix lir/simd`: **TOTAL 46 PASS 46 FAIL 0 SKIP 0 XFAIL 0 (`WEAK-NATIVE 0`)**
  - `mir/simd_interp opt/simd_const`: **TOTAL 182 PASS 182 FAIL 0 SKIP 0 XFAIL 0 (`WEAK-NATIVE 0`)**
  - `--smoke`: **TOTAL 54 PASS 54 FAIL 0 SKIP 0 XFAIL 0**
- **Structural & Harness Checks**:
  - `python tools/archcheck.py`: `archcheck: 260 files scanned, 0 violations`
  - `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`
  - `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T472`: 0 REFUSED

## Files changed
- compiler/lir/builder.ax
- compiler/target/x64/frame.ax
- compiler/target/x64/isel.ax
- compiler/target/x64/mod.ax
- tests/mir/simd_interp/aggregates.ax
- tests/mir/simd_interp/bitcast.ax
- tests/mir/simd_interp/const_items.ax
- tests/mir/simd_interp/float_cast.ax
- tests/mir/simd_interp/float_lanes_f32.ax
- tests/mir/simd_interp/float_lanes_f64.ax
- tests/mir/simd_interp/gen_simd_interp.py
- tests/mir/simd_interp/int_cast.ax
- tests/mir/simd_interp/int_lanes_i16.ax
- tests/mir/simd_interp/int_lanes_i32.ax
- tests/mir/simd_interp/int_lanes_i64.ax
- tests/mir/simd_interp/int_lanes_i8.ax
- tests/mir/simd_interp/int_lanes_isize.ax
- tests/mir/simd_interp/int_lanes_u16.ax
- tests/mir/simd_interp/int_lanes_u32.ax
- tests/mir/simd_interp/int_lanes_u64.ax
- tests/mir/simd_interp/int_lanes_u8.ax
- tests/mir/simd_interp/int_lanes_usize.ax
- tests/mir/simd_interp/lane_counts.ax
- tests/mir/simd_interp/mask_lanes.ax
- tests/mir/simd_interp/mem_masked.ax
- tests/mir/simd_interp/qa_kernel_i16.ax
- tests/mir/simd_interp/qa_kernel_i8.ax
- tests/mir/simd_interp/qa_kernel_u8.ax
- tests/mir/simd_interp/qa_mem_edges.ax
- tests/mir/simd_interp/trap_abs_min.ax
- tests/mir/simd_interp/trap_add_overflow_i32.ax
- tests/mir/simd_interp/trap_add_overflow_u8.ax
- tests/mir/simd_interp/trap_div_min_neg1.ax
- tests/mir/simd_interp/trap_div_zero.ax
- tests/mir/simd_interp/trap_lane_extract_dynamic_oob.ax
- tests/mir/simd_interp/trap_lane_insert_dynamic_oob.ax
- tests/mir/simd_interp/trap_mem_gather_active_oob.ax
- tests/mir/simd_interp/trap_mem_load_active_oob.ax
- tests/mir/simd_interp/trap_mem_load_offset_overflow.ax
- tests/mir/simd_interp/trap_mem_load_offset_past_end.ax
- tests/mir/simd_interp/trap_mem_scatter_active_oob.ax
- tests/mir/simd_interp/trap_mem_store_active_oob.ax
- tests/mir/simd_interp/trap_mul_overflow_i64.ax
- tests/mir/simd_interp/trap_mul_overflow_u64.ax
- tests/mir/simd_interp/trap_neg_min.ax
- tests/mir/simd_interp/trap_precedence_div_zero_before_overflow.ax
- tests/mir/simd_interp/trap_precedence_overflow_before_div_zero.ax
- tests/mir/simd_interp/trap_reduce_add_checked.ax
- tests/mir/simd_interp/trap_rem_min_neg1.ax
- tests/mir/simd_interp/trap_rem_zero_u32.ax
- tests/mir/simd_interp/trap_shl_count_eq_bits.ax
- tests/mir/simd_interp/trap_shr_count_negative.ax
- tests/mir/simd_interp/trap_sub_overflow_i8.ax
- tests/mir/simd_interp/trap_sub_underflow_u16.ax
- tests/opt/simd_const/fold_int_i16.ax
- tests/opt/simd_const/fold_int_i32.ax
- tests/opt/simd_const/fold_int_i64.ax
- tests/opt/simd_const/fold_int_i8.ax
- tests/opt/simd_const/fold_int_u16.ax
- tests/opt/simd_const/fold_int_u32.ax
- tests/opt/simd_const/fold_int_u64.ax
- tests/opt/simd_const/fold_int_u8.ax
- tests/opt/simd_const/fold_masks.ax
- tests/opt/simd_const/fold_trap_add_overflow.ax
- tests/opt/simd_const/fold_trap_div_zero.ax
- tests/opt/simd_const/fold_trap_min_neg1.ax
- tests/opt/simd_const/fold_trap_shift_range.ax
- tests/opt/simd_const/qa_kernel_i16_o1.ax
- tests/opt/simd_const/qa_kernel_i8_o1.ax
- tests/opt/simd_const/qa_kernel_u8_o1.ax
- tests/run/simd/sse2_native/sse2_abi_spill_memory.ax
- tests/run/simd/sse2_native/sse2_bit_shift_shuffle_reduce.ax
- tests/run/simd/sse2_native/sse2_float_ops_cmp_mask.ax
- tests/run/simd/sse2_native/sse2_int_arith_sat_mul.ax
- tests/std/simd/mask_and_reductions.ax
- tests/std/simd/memory_ops.ax
- tests/std/simd/panic_clamp_bounds.ax
- tests/std/simd/panic_from_slice_oob.ax
- tests/std/simd/vector_aliases_and_ops.ax
- tests/std/tensor_matrix/matrix_and_kernels.ax
- tests/std/tensor_matrix/panic_matmul_dim.ax
- tests/std/tensor_matrix/panic_tensor_oob.ax
- tests/std/tensor_matrix/soa_bundles.ax
- tests/std/tensor_matrix/tensor_views.ax
