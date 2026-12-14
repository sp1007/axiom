# Phase P12 — Numeric, Floating Point & SIMD Conformance Summary (`tests/conformance/p12`)

Phase gate: `T312` (`spec/ROADMAP.md` §3 P12, epics `E12.1`–`E12.5`). Phase review:
`_workspaces/reports/phase-P12-review.md`.

| Epic | Directory | Spec | Exit criterion (ROADMAP / T312) | Test IDs | Results (T312 gate, `--no-cache`) |
|---|---|---|---|---|---|
| E12.1 Integer model completion | `e12_1_integers/` | SPEC-40 | 128-bit & wrapping/checked/saturating/bit/conversion/endian conformance | 172 (150 `run`, 22 `ui`) | 472/472 PASS |
| E12.2 Floating-point semantics & mixed-type matrix | `e12_2_floating_point/` + `tests/run/numeric/mixed_expr_matrix/` | SPEC-41, REQ-OWNER-007 | Complex mixed-type expression matrix Patterns A–D + IEEE-754 float / NaN / signed zero / subnormals / Win64 XMM ABI / `std.math` / fmt-parse roundtrip | 5 + 3 (6 `run`, 2 oracle `.test`) | 15/15 + 5/5 PASS |
| E12.3 Portable SIMD & vector types | `e12_3_simd_vectors/` | SPEC-42 | Portable `Vector<T, N>` / `Mask<N>` / `TensorView` / `MatrixView` / masked gather-scatter / lane panic conformance | 9 (`run`) | 27/27 PASS |
| E12.4 SIMD backend (SSE2/AVX2/FMA) | `e12_4_simd_backend/` | SPEC-43 | SSE2/AVX2/FMA differential interp/native vector kernels, Win64 XMM/`VZEROUPPER` hygiene, encoding & `@arch` unsafe gating | 12 (10 `run`, 1 `ui`, 1 oracle `.test`) | 32/32 PASS |
| E12.5 CPU features & `@multiversion` | `e12_5_multiversioning/` | SPEC-44 | CPUID/XGETBV consistency, `@target_feature` & `@multiversion` dispatcher semantics, Win64 ABI & inliner legality | 8 (3 `run`, 4 `ui`, 1 oracle `.test`) | 14/14 PASS |
| **Total** | **`conformance/p12` + `run/numeric/mixed_expr_matrix`** | **SPEC-40..44** | **All P12 epic exit criteria** | **209** | **565/565 PASS, `WEAK-NATIVE 0`** |

Every `run` test executes in `interp`, `native`, and `native-O1` and compares observable output (`exit:` and/or exact `stdout:`); the T312 gate run reported `TOTAL 565 PASS 565 FAIL 0 SKIP 0 XFAIL 0` and `WEAK-NATIVE 0`.

Gate notes (T312):
- Native-evidence mutation spot-proof on `e12_5_multiversioning/multiversion_abi_and_semantics.ax` (`exit: 83` → `84` in snapshot only): `TOTAL 3 PASS 0 FAIL 3` (`interp`, `native`, `native-O1` all failed with `exit code 83, expected 84`), restored byte-identically.
- All 337 P12 requirements reported by `reqcov.py --phase P12-numeric-floating-point-simd` are `done` (`reqcov.py --strict`: `gaps: 0`, `COVERAGE OK`).
