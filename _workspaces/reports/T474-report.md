# T474 report

## Summary
Created the `E12.4` SIMD backend differential conformance suite under `tests/conformance/p12/e12_4_simd_backend/` certifying `SPEC-43` (`AXS-SBE-001`..`052`, `REQ-SIMD-118`..`123`, `194`..`207`, `280`..`285`, `331`, `334`):

- **Differential SIMD Kernels (`--interp` vs native SSE2 `-O0`/`-O1` and native AVX2/FMA3 `-O0`/`-O1` across 64-bit, 128-bit, 256-bit, and 512-bit vectors & masks):**
  - `dot_product_widths.ax`: `f32`, `f64`, and `i32` dot products across 64-bit (`Vector<f32, 2>`), 128-bit (`f32x4`, `i32x4`), 256-bit (`f32x8`, `f64x4`, `i32x8` SSE2 split vs `@target_feature("avx2,fma")` YMM+VFMADD213), and 512-bit (`Vector<f32, 16>`, `Vector<i32, 16>`) with non-multiple tail remainders (`len = 37`) and exact single-rounding `f64` FMA parity.
  - `matmul_4x4.ax`: Column-major 4x4 `f32` and `f64` matrix multiply comparing scalar reference, SSE2 (`f32x4`, `f64x2`), and `@target_feature("avx2,fma")` (`f32x8` paired columns, `f64x4` full columns with `VFMADD213PS`/`PD`).
  - `fir_filter.ax`: 7-tap FIR filter across unaligned sliding-window offsets (`n_out = 41`) for 64-bit, 128-bit, 256-bit (SSE2 & AVX2+FMA), and 512-bit vectors with scalar tail epilogue.
  - `rgba_alpha_blend.ax`: RGBA pixel alpha blend and saturating additive composite across 64-bit (`Vector<u8, 8>`), 128-bit (`u8x16`), 256-bit (`u8x32` AVX2), and 512-bit (`Vector<u8, 64>`), exercising widening casts, saturating arithmetic, shifts, masks, and `simd_select`.
  - `byte_histogram.ax`: 16-bin byte histogram + `[64, 192)` range classification across 64-bit, 128-bit, 256-bit (AVX2), and 512-bit vectors and `Mask<8|16|32|64>`, preserving loop-carried bin-update dependencies and capability-disjoint `view`/`mut_view` semantics.
  - `masked_gather_scatter.ax`: Masked loads/stores and masked gather/scatter across 64-bit, 128-bit, 256-bit (SSE2 scalarized fallback vs AVX2 hardware `VGATHERDPS`/`VGATHERDPD`), and 512-bit vectors, verifying inactive-lane OOB safety and duplicate-index scatter ascending-lane determinism.
  - `avx2_cli_differential.ax`: Whole-program `--target-feature=+avx2,+fma` differential run across 256-bit/512-bit FMA dot product, exact `f64x4` `VFMADD213PD`, `u8x32` saturating add, `i32x8` wrapping mul, and masked gather/scatter.
- **Win64 Vector ABI, `XMM6`–`XMM15` Preservation, `VZEROUPPER` Hygiene & Non-Temporal Streaming:**
  - `win64_abi_xmm_vzeroupper_stress.ax`: 20 live 128-bit and 256-bit vectors (> 16 XMM/YMM registers) held across nested Win64 calls (baseline SSE2 <-> `@target_feature("avx2,fma")`), 6-argument mixed-width Win64 indirect/stack-slot passing with 512-bit `sret` return, and bit-exact preservation of `-0.0`, subnormals, and NaN payloads.
  - `nontemporal_prefetch_fence.ax`: 128-bit and 256-bit non-temporal stores (`store_nontemporal_*`, `store_nontemporal256_*`) into `@align(16)`/`@align(32)` `@repr(C)` frames, `load_nontemporal_i128`, `prefetch_t0/t1/t2/nta`, `sfence`/`lfence`/`mfence`/`pause`, and pure value intrinsics (`paddb_128`, `pmaddwd_128`, `pshufb_128`, `vpaddd_256`, `vfmadd213_ps256`).
- **Machine-Code Encoding & `VZEROUPPER` Hygiene Oracle (`encoding_and_hygiene.test`):**
  - `encoding_kernels.ax` + `check_encoding_and_hygiene.py` + `encoding_and_hygiene.test`: Compiles `encoding_kernels.ax` as COFF `.obj` under baseline SSE2 and `--target-feature=+avx2,+fma`, disassembles with `objdump -d -w`, verifies SSE2/SSE4.1 (`pmulld`, `roundps`)/AVX2 (`vpaddd`, `vpmulld`, `vgatherdps`)/FMA3 (`vfmadd213ps`, `vfmadd213pd`)/non-temporal (`movntdq`, `movntps`, `movntpd`, `prefetcht0..nta`, `sfence`/`lfence`/`mfence`/`pause`), verifies `vzeroupper` (`c5 f8 77`) before every `call`/`ret` in YMM-touching bodies (and zero `vzeroupper` in non-YMM bodies), and re-assembles every emitted VEX (`c4`/`c5`) and 3-byte escape (`0f 38`/`0f 3a`) instruction with GNU `as --64` for byte-exact parity (ADR-0034).

## Files changed
- tests/conformance/p12/e12_4_simd_backend/avx2_cli_differential.ax
- tests/conformance/p12/e12_4_simd_backend/byte_histogram.ax
- tests/conformance/p12/e12_4_simd_backend/check_encoding_and_hygiene.py
- tests/conformance/p12/e12_4_simd_backend/dot_product_widths.ax
- tests/conformance/p12/e12_4_simd_backend/encoding_and_hygiene.test
- tests/conformance/p12/e12_4_simd_backend/encoding_kernels.ax
- tests/conformance/p12/e12_4_simd_backend/fir_filter.ax
- tests/conformance/p12/e12_4_simd_backend/masked_gather_scatter.ax
- tests/conformance/p12/e12_4_simd_backend/matmul_4x4.ax
- tests/conformance/p12/e12_4_simd_backend/nontemporal_prefetch_fence.ax
- tests/conformance/p12/e12_4_simd_backend/rgba_alpha_blend.ax
- tests/conformance/p12/e12_4_simd_backend/win64_abi_xmm_vzeroupper_stress.ax

## Tests
All builds and tests were run inside the isolated snapshot `build-snap-T474/` (HEAD `0152191` + T474's 12 files only):
- **Stage-2/3 compiler build (`build-snap-T474/build/axiomc2.exe`):**
  - `python tools/build_axiomc.py --out build --stage 2`
  - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 851b5b3ed68c2337717ec6bd1a260c427d26357eced29aad4319837644046696`, `STAGE0-GUARD OK`.
- **Targeted `e12_4_simd_backend` suite (`--no-cache`, `-j 2`):**
  - `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal --filter e12_4_simd_backend --verbose --no-cache -j 2`
  - `TOTAL 28 PASS 28 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0` (all 9 `.ax` differential tests pass bit-identically across `interp`, `native`, and `native-O1`, plus `encoding_and_hygiene.test` `E12_4-ENCODING PASS`).
- **Native-evidence mutation spot-proof (snapshot only, restored after):**
  - Mutated `dot_product_widths.ax` expected digest `00000000ffffddc0` -> `00000000ffffddc1` inside `build-snap-T474/`; `axtest.py --filter e12_4_simd_backend/dot_product_widths --no-cache` reported `TOTAL 3 PASS 0 FAIL 3` (`interp`, `native`, and `native-O1` all failed at byte 87).
- **Smoke suite:**
  - `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal --smoke --baseline _workspaces/baseline-failures.txt -j 2`
  - `TOTAL 57 PASS 57 FAIL 0 SKIP 0 XFAIL 0`, `BASELINE OK`.
- **Structural, requirement coverage, and harness checks:**
  - `python tools/archcheck.py` (in `build-snap-T474`): `archcheck: 271 files scanned, 0 violations`.
  - `python .claude/skills/axiom-tasks/scripts/reqcov.py --strict`: `gaps: 0`, `COVERAGE OK` (exit 0).
  - `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK` (exit 0).
  - `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T474`: verified clean (0 REFUSED).

## Spec deviations
none

## Follow-ups
none

STATUS: COMPLETE round=0
