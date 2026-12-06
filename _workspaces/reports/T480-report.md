STATUS: COMPLETE round=1

# T480 Implementation Report — E12.2 IEEE-754 `f16` scalar lattice, `bf16` storage/SIMD model & SSE2/F16C lowering

## Summary
- Added IEEE-754 half-precision `f16` (`TY_F16`, sentinel `TYPEID_F16 = 0x3FFF0F16u32`, 2-byte size/align) to the compiler type system, resolver (as a compiler-known primitive head without shifting prelude SymbolIds), type checker promotion lattice (`I < f16 < f32 < f64`: implicit widening in mixed expressions, explicit narrowing `x as f16`, literal range checking), and const-eval session (`compiler/interp_opt/session.ax`).
- Added bit-exact IEEE-754 `f16 <-> f32` and `f16 <-> f64` (`roundTiesToEven`, single rounding) conversion helpers in `compiler/types/types.ax`, `to_bits_f16`/`from_bits_f16` intrinsics (`INTR_WIDTH_F16`, oracle + native together per ADR-0049 `INV-FLT-INTR`), and full `f16` associated constants, byte/bit conversions, and classification members in `std/core/float.ax`.
- Lowered `f16` scalar binary arithmetic and comparisons in `compiler/mir/builder.ax` by promoting `f16 -> f32` (`MIR_CAST_FLOAT_CONVERT`), executing homogeneous `f32` operations (exact single rounding since `24 >= 2*11 + 2`), and narrowing arithmetic results back to `f16`. Updated `compiler/verify/verifier.ax` and `compiler/mir/mir.ax` for `f16` verification and formatting.
- Implemented `f16` oracle evaluation in `compiler/interp/interp.ax` (casts, bitcasts, unary ops, binary ops, const eval) and native x86-64 lowering in `compiler/lir/builder.ax`, `compiler/target/x64/encode.ax`, `compiler/target/x64/frame.ax`, `compiler/target/x64/isel.ax`, and `compiler/target/x64/mod.ax` (2-byte GPR storage, bit-exact software `X64_MI_CVTF16_TO_F32` / `X64_MI_CVTF32_TO_F16` / `X64_MI_CVTF64_TO_F16` emitters, F16C VEX instruction encoders `x64_vcvtph2ps_rr` / `x64_vcvtps2ph_rr`, and P12 512-bit vector legalizer boundary `X64_MAX_VEC_BITS = 256`, `X64_ALLOW_AVX512_EVEX = false`, `x64_legalize_vector_width`).
- Added `bf16` storage/conversion/dot-product module `std/num/bf16.ax` (`from_bits`, `to_bits`, `to_f32`, `from_f32` with IEEE-754 `roundTiesToEven`, `to_le_bytes`, `from_le_bytes`, classification helpers, and 4-lane chunked `dot_bf16`). Prohibited scalar binary arithmetic operators (`+`, `-`, `*`, `/`) on `bf16` (including mixed `bf16`/`f16` expressions) in `compiler/types/typeck.ax` with append-only diagnostic `AX_TYPE_BF16_NO_ARITHMETIC` (`306u32` in `compiler/diag/code.ax`).
- Note on `std/simd/mod.ax`: `T467` currently holds `locks: [std/simd/mod.ax]`; `dot_bf16` is exported from `std/num/bf16.ax` without touching `std/simd/mod.ax`.

## Verification
- Stage-3 fixed-point build (`python tools/build_axiomc.py --out build-T480 --stage 3`):
  - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == c756fc378bce6f167b30450fb46a80224dce8c4ad992016127b62adcf04e9003` (10,236,416 bytes)
  - `STAGE0-GUARD OK: axiomc1 and B produced byte-identical .exe on 6 smoke program(s) (O1, incl. Xin chào thế giới)`
- Targeted `axtest.py` (`build-T480/axiomc2.exe`):
  - `run/float16`: `TOTAL 7 PASS 7 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0` (`f16_lattice.ax` interp/native/native-O1, `bf16_storage.ax` interp/native/native-O1, `bf16_no_arith.ax` UI compile-fail)
  - `--smoke`: `TOTAL 59 PASS 59 FAIL 0 SKIP 0 XFAIL 0`
  - `encode` (`encode/encode_tables_current.test encode/axiom/gnu_as_vectors.ax` after `python tools/gen_encode_tests.py`): `TOTAL 4 PASS 4 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`
- `python tools/archcheck.py`: `256 files scanned, 0 violations`
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T480`: 0 `REFUSED`
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`

## Files changed
- compiler/diag/code.ax
- compiler/interp/interp.ax
- compiler/interp_opt/session.ax
- compiler/lir/builder.ax
- compiler/mir/builder.ax
- compiler/mir/mir.ax
- compiler/resolve/resolver.ax
- compiler/target/x64/encode.ax
- compiler/target/x64/frame.ax
- compiler/target/x64/isel.ax
- compiler/target/x64/mod.ax
- compiler/types/layout.ax
- compiler/types/typeck.ax
- compiler/types/types.ax
- compiler/verify/verifier.ax
- std/core/float.ax
- std/num/bf16.ax
- tests/encode/axiom/gnu_as_vectors.ax
- tests/run/float16/bf16_no_arith.ax
- tests/run/float16/bf16_storage.ax
- tests/run/float16/f16_lattice.ax
