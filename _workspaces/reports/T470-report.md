STATUS: COMPLETE round=0

# T470 — E12.4 — LIR Vector Types (`v128`/`v256`/`v512`), Legalizer Splitting/Scalarization & Windows x64 Vector ABI

## Summary
Implemented the LIR vector value types, register classes, vector instruction set, memory flags (`nontemporal`, `aligned`, `volatile`), MIR-to-LIR vector legalizer (sub-128-bit promotion, target-feature-aware `v256`/`v512` splitting vs `avx2` preservation, deterministic scalarization of integer `/` / `%` / checked arithmetic), and Windows x64 vector/mask ABI classification & 16/32-byte stack alignment per `SPEC-43` (`AXS-SBE-001..021`) and `SPEC-04` (`AXS-EXT-050..051`).

## Key Changes
1. **LIR Data Model & Text Printer (`compiler/lir/lir.ax`, `compiler/lir/mod.ax`)**:
   - Added `LIR_TYPE_V128`, `LIR_TYPE_V256`, `LIR_TYPE_V512` (alongside scalar `LIR_TYPE_*` and `LIR_ELEM_*` lane element kinds), `LIR_REG_CLASS_VEC128`, `LIR_REG_CLASS_VEC256`, `LIR_REG_CLASS_VEC512`, `LIR_REG_CLASS_MASK`, `LIR_REG_CLASS_PRED`, and memory flags `LIR_MEM_FLAG_NONE`, `LIR_MEM_FLAG_VOLATILE`, `LIR_MEM_FLAG_NONTEMPORAL`, `LIR_MEM_FLAG_ALIGNED`.
   - Added LIR vector instructions `LIR_INST_VLOAD`..`LIR_INST_VREDUCE` (`106..143`), covering aligned/unaligned/nontemporal vector load/store, masked load/store, gather/scatter, `prefetch` (`nta`/`t2`/`t1`/`t0`), splat, extract, insert, shuffle, arithmetic, saturating add/sub, bitwise, shifts, compare, select, bitmask, cast, bitcast, FMA, rounding, and horizontal reductions.
   - Extended `LirVReg`, `LirStackSlot` (`align`), `LirInst` (`mem_align`, `addr_space`, `mem_flags`, `vec_elem_kind`, `vec_lanes`, `vec_op_sub`, `third`, `fourth`, `shuffle_indices`, `shuffle_count`), and `LirFrameReq` (`requires_32_byte_alignment`, `uses_vec128`, `uses_vec256`, `max_slot_align`), plus deterministic LIR text printing that preserves byte-identical output for all non-vector LIR bodies.
2. **MIR-to-LIR Vector Legalizer (`compiler/lir/builder.ax`)**:
   - Detects function-level `@target_feature(...)` (`sse4.1`, `avx2`, `fma`, `avx512f`) from `HirItem.attrs`.
   - Legalizes 128-bit vectors to `V128`/`Vec128`, promotes sub-128-bit vectors (`i32x2`, `i16x4`, `u8x8`, `f32x2`, etc.) into low lanes of `V128` with exact byte transfer width, splits 256-bit and 512-bit (and wider) vectors into `2x`/`4x` `V128` chunks on baseline SSE2 or preserves native `V256`/`Vec256` (splitting 512-bit into `2x V256`) when `avx2` is active.
   - Deterministically scalarizes integer vector `/`, `%`, checked `+`/`-`/`*`, and `sat_mul` in ascending lane order with overflow checks.
   - Handles all six MIR SIMD rvalues (`VectorOp`, `Splat`, `Extract`, `Insert`, `Shuffle`, `Reduce`), vector copy lowering, `TY_VECTOR`/`TY_MASK` `Copy` and Win64 indirect aggregate classification, and 16/32-byte stack slot & frame alignment propagation.
3. **Windows x64 Vector & Mask ABI (`compiler/abi/win64.ax`, `compiler/abi/mod.ax`)**:
   - Added `WIN64_VEC128_ALIGN` (`16`), `WIN64_VEC256_ALIGN` (`32`), `win64_is_vector_type`, `win64_is_mask_type`, `win64_vector_slot_align`, and `win64_align_stack_32`.
   - Extended `AbiArg` (`align`) and `AbiSig` (`max_arg_align`) to preserve 16/32-byte alignment for `Vector<T, N>` and `Mask<N>` indirect parameters/returns (`size > 8`) and propagate `max_slot_align` / `requires_32_byte_alignment` into `LirBody.frame_req` during `lir_lower_abi_in_arena`.
4. **Tests (`tests/lir/simd/*`, `tests/abi/win64_simd/*`)**:
   - Added baseline SSE2 vector lowering, sub-128 promotion, `v256 -> 2x v128` / `v512 -> 4x v128` splitting, scalarization, and `@target_feature("avx2")` `v256` preservation tests under `tests/lir/simd/`.
   - Added Windows x64 vector/mask ABI lowering and 16/32-byte stack slot alignment tests under `tests/abi/win64_simd/`.

## Verification
- **Stage-3 Fixed-Point Build (`build-T470`)**: `FIXED-POINT (O1) OK` (`sha256(axiomc2_O1) == sha256(axiomc3_O1) == 16552e965c456fecbaf556b52f02652f612dbc3d91207632c8ffdfdcde308db1`, `10352640 bytes`), `STAGE0-GUARD OK` (6/6 smoke `.exe` byte-identical).
- **Targeted Tests (`build-T470/axiomc2.exe`)**:
  - `lir/simd abi/win64_simd`: `TOTAL 4 PASS 4 FAIL 0`, `WEAK-NATIVE 0`.
  - `lir abi` (full suite): all `tests/lir/*` and `tests/abi/*` passed (`0 FAIL`, `WEAK-NATIVE 0`), and `tests/selfhost/lir/qa_lir_from_mir_and_seam.ax` verified `OK LIR From MIR`, `OK qa_lir_from_mir`, `OK QA LIR Seam & Edge Cases`, `OK qa_lir_seam_edge` (exit 0).
  - `--smoke`: `TOTAL 57 PASS 57 FAIL 0`.
- **Hygiene**: `tools/archcheck.py` (`0 violations`), `taskctl.py changes T470` (`0 REFUSED`), `harness_check.py` (`HARNESS OK`).

## Files changed
- compiler/abi/mod.ax
- compiler/abi/win64.ax
- compiler/lir/builder.ax
- compiler/lir/lir.ax
- compiler/lir/mod.ax
- tests/abi/win64_simd/win64_vec_abi_lir.ax
- tests/abi/win64_simd/win64_vec_abi_lir.test
- tests/lir/simd/check_split_no_v256.py
- tests/lir/simd/check_split_no_v256.test
- tests/lir/simd/vec_avx2_preserve.ax
- tests/lir/simd/vec_avx2_preserve.test
- tests/lir/simd/vec_ops_baseline.ax
- tests/lir/simd/vec_ops_baseline.test
