# T473a report — E12.4: x86-64 feature mask LIR→MI, SSE4.1 selection, V256 as two 128-bit halves

## Summary
Round 0. The first pass was BLOCKED (lir.ax and builder.ax were only under `locks:`). The orchestrator
moved them into `paths:`, and the task is now implemented:

1. **Feature mask carried from LIR to MI.**
   - `LirFrameReq.target_features: u64` (default `3` = sse|sse2) is filled by the LIR builder for
     each body.
   - The value is `x64_effective_features(session, fn_mask)` from T476's table in
     `compiler/hir/hir.ax`, so it is forward-closed: `avx2` implies `sse4.1`.
   - `fn_mask` = `HirItem.target_features` | the parsed `@target_feature` strings of the fn item.
   - The session mask comes from `Thir.session_target_features` (`--target-feature`).
   - isel copies the mask into `X64MIBody.target_features` (both the raw and the opt isel entries).
     Each vector MI of an `sse4.1` body carries `X64_VEC_FLAG_SSE41` (bit 40) in its packed immediate.
   - The builder's private hand-written closure (`lb_apply_feature_token`) is removed. Its `fma ⇒ avx2`
     rule was wrong; T476's table is now the single source of truth.
2. **SSE4.1 forms (SPEC-43 AXS-SBE-042)**, selected in `frame.ax` only when the flag is present.
   Without the flag the T472 SSE2 sequences are emitted byte-for-byte unchanged.
   - Integer ops: PMULLD for i32/u32 wrapping mul (also used by the mul-reduction tree);
     PMINSB/PMAXSB, PMINSD/PMAXSD, PMINUW/PMAXUW, PMINUD/PMAXUD.
   - Compares: PCMPEQQ for 64-bit integer `eq`/`ne`.
   - Select: PBLENDVB / BLENDVPS / BLENDVPD, with the byte mask widened by PMOVSXBW/BD/BQ.
   - Lane access: PINSRB/D/Q and PEXTRB/D/Q (f32/f64 inserts go through a GPR).
   - Widening int→int casts: PMOVSX*/PMOVZX*.
   - Mask reductions: PTEST for `all`/`any`/`none`. Junk lanes are shifted out with PSLLDQ; `all`
     uses CF against a shifted 0x01-byte constant.
   - Rounding: ROUNDPS/ROUNDPD for floor (0x09), ceil (0x0A) and trunc (0x0B). `simd_round`
     (`LIR_VROUND_NEAREST_EVEN`, which the oracle defines as ties-away-from-zero) uses
     `ROUND(x + copysign(pred(0.5), x), trunc)`.
3. **V256 lowered as two 128-bit halves.** There is no YMM path yet (T473b).
   - `isel_lower_vec_wide` handles every vector instruction that has a value wider than 16 bytes:
     a `LIR_TYPE_V256` chunk, a mask slice of more than 16 lanes, the source of a widening cast, or
     a shuffle input. It emits 128-bit MI on the halves at +0/+16 of the 32-byte frame slot.
   - Covered: load/store, splat, lane-wise unary/binary ops, compares, select, FMA.
   - Lane-crossing cases are handled explicitly:
     - extract/insert in the high half;
     - shuffles V256→V256/V128 and V128→V256 (two gathers plus a per-lane pick);
     - halving-tree reductions;
     - masked load/store and gather/scatter (per half, with the element or index offset advanced);
     - widening/narrowing casts and bitcasts.
   - Two isel pseudo kinds support assembling narrow results: `X64_VEC_PSEUDO_SHR_BYTES` (PSRLDQ)
     and `X64_VEC_PSEUDO_MERGE` (PUNPCKL{WD,DQ,QDQ}).
   - A 32-lane mask is passed to BITMASK/REDUCE as XMM0 = lanes 0..15 and XMM1 = lanes 16..31.
   - `frame.ax` gives wide vregs 32-byte slots (`x64_vreg_vec_slot_bytes`) at the -O0 layout, the
     -O1 spill slot and the interval setup. Wide vregs are GPR-class and `must_stack`, so -O1 never
     assigns them an XMM register.
   - Ordered (`*_ordered`) reductions of a V256 are scalarized in the LIR builder (left-to-right), so
     their result is the strict sequential fold.

## Miscompile witness (HEAD df8c364b, before the change)
- Compiler: `_workspaces/artifacts/compiler-cache/axiomc2_O1_929647aa1af715ee.exe`.
  Its `inputs.json` matches every `compiler/` and `std/` file of HEAD (0 of 291 differ).
- Command: `axtest --no-cache -j 2 run/simd/v256_split run/simd/sse41_native`.
- Result: all three v256 tests pass under interp and fail natively at -O0 and -O1. The exit code is
  the number of failed lane checks:
  - `v256_cross_half_ops.ax`: native exit 83, native-O1 exit 83;
  - `v256_f32x8_f64x4_arith.ax`: native exit 36, native-O1 exit 36;
  - `v256_int_cmp_select_mask.ax`: native exit 42, native-O1 exit 42.

  The old isel treated every V256 value as a single 16-byte XMM value, so the high 16 bytes were
  never computed. The sse41_native tests pass at HEAD because the SSE2 forms are correct; they are
  the semantic check for the new forms.
- With this change, all 9 v256 runs and all 6 sse41 runs pass (interp, native, native-O1).

## Tests added
- `tests/run/simd/v256_split/`: `avx2` functions over f32x8, f64x4, i32x8, u32x8, u8x32 and i16x16:
  - arithmetic, min/max, neg/abs/sqrt, floor/ceil/trunc/round tie cases (bit compares), FMA;
  - compares with 8/16/32-lane masks, select, bitmask, all/any/none across halves, u32 min/max with
    the sign bit set;
  - extract/insert in the high half, cross-half shuffles, reductions (tree and ordered), casts
    (i16x8↔i32x8, i32x8↔f32x8 saturating), masked load/store, gather.

  Every check is against a scalar reference; each test has stdout and exit-code checks.
- `tests/run/simd/sse41_native/`:
  - `sse41_attr_forms.ax`: `@target_feature("sse4.1")` functions for every form listed above,
    including unsigned 32-bit min/max with the sign bit set, blends with mixed masks, insert/extract
    of every width, widening casts, PTEST on a mask whose only set lane is the last one, rounding
    ties and the sign of zero, pred(0.5), 2^23+1 and 2^52+1.
  - `sse41_cli_flag.ax`: the same forms reached through `--target-feature=+sse4.1` (the main body
    included).
- `tests/lir/simd_sse41/`: `check_sse41_forms.py` plus `sse41_forms.ax`, using
  `skip-unless: tool objdump` and `tool as`.
  - It builds a COFF object three times: no flag, `+sse4.1`, `+avx2`.
  - It checks, for each of 20 forms, that `s41_*` and `avx2_*` contain the SSE4.1 mnemonic, and that
    `base_*` contains no SSE4.1 instruction without a flag but contains the mnemonic with `+sse4.1`
    or `+avx2`.
  - Every distinct SSE4.1 instruction is re-assembled with GNU as 2.46 and must give identical
    bytes. Result: `SSE41-FORMS PASS 180 22`.

## Verification (snapshot `build-snap-T473a`, `-j 2`)
- `tools/build_axiomc.py --out build`: stage 1 OK; seeded stage 2 and stage 3 OK;
  FIXED-POINT (O1) OK with sha256(axiomc2) == sha256(axiomc3) == c580903c…; STAGE0-GUARD OK.
- Task tests and affected groups (`run/simd lir/simd lir/simd_sse41 conformance/p12 abi/win64_simd encode`):
  TOTAL 576, PASS 575, FAIL 1, WEAK-NATIVE 0. The one failure is
  `abi/win64_simd/win64_vec_abi_lir.test`, which also fails at HEAD (see Notes).
- `--affected` on the 4 changed compiler modules (318 ids: the selfhost `lir`/x64 backend groups and
  `selfhost/obj_link_driver/bundles_current.test`): TOTAL 498, PASS 498, FAIL 0, WEAK-NATIVE 0.
- `--smoke` (seed 735114581, 33 groups): TOTAL 59, PASS 59, FAIL 0. The 3 WEAK-NATIVE entries are
  pre-existing smoke picks, none of them this task's tests.
- `tools/archcheck.py`: 260 files scanned, 0 violations.
- The new tests under axiomc1 (main tree): 16 results, all pass once the objdump NOP-padding fix was in.

## Notes / decisions
- **Bootstrap shortcut.** The session mask reaches the builder by reading
  `(*(b.interner as *const Thir)).session_target_features`.
  - This works because `Thir`'s first field is its `TypeInterner`, and the native pipeline passes
    `&thir.interner`.
  - The read is guarded: it happens only when the builder has a HIR, and the value must contain the
    baseline, be below 2^14 and equal its own closure. Otherwise the baseline is used.
  - A clean API (passing the session mask into `lir_build*`) needs `compiler/backend/session.ax`,
    which is outside this task.
- **`round_ties_even`.** std.simd has no lane-wise ties-to-even rounding, so the ROUNDPS imm 0x08
  form has no source route. `simd_round` is ties-away and uses the sequence above. The tests check
  the scalar `round_ties_even` from an `sse4.1` body.
- **f64x4 FMA on the baseline path** still uses T472's mul+add pair (not fused). The v256 test uses
  operands whose product is exact; a fused FMA belongs to the FMA/YMM task.
- **Pre-existing failure, not caused by this change:** `abi/win64_simd/win64_vec_abi_lir.test`
  fails with AX_TARGET_FEATURE_MISMATCH at HEAD as well (checked with the HEAD axiomc2 above). It is
  not listed in `_workspaces/baseline-failures.txt`.

## Files changed
- compiler/lir/lir.ax
- compiler/lir/builder.ax
- compiler/target/x64/isel.ax
- compiler/target/x64/frame.ax
- tests/run/simd/v256_split/v256_f32x8_f64x4_arith.ax
- tests/run/simd/v256_split/v256_int_cmp_select_mask.ax
- tests/run/simd/v256_split/v256_cross_half_ops.ax
- tests/run/simd/sse41_native/sse41_attr_forms.ax
- tests/run/simd/sse41_native/sse41_cli_flag.ax
- tests/lir/simd_sse41/check_sse41_forms.py
- tests/lir/simd_sse41/check_sse41_forms.test
- tests/lir/simd_sse41/sse41_forms.ax
- _workspaces/reports/T473a-report.md

STATUS: COMPLETE round=0
