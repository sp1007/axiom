# T479 report

## Summary
Added the `E12.5` CPU feature detection, `@target_feature` safety, and `@multiversion` conformance suite under `tests/conformance/p12/e12_5_multiversioning/` (`SPEC-44 AXS-CPU-001`..`040`, `ASIMD-71`..`75`, `ASIMD-78`, `REQ-SIMD-218`, `REQ-SIMD-220`, `REQ-SIMD-224`):

1. **`cpuid_xgetbv_consistency.ax` (`run`, `interp`/`native`/`native-O1`, computed exit `77` + exact `stdout`)**:
   - Cross-checks live `cpuid_count` leaves (`0`, `1`, `7`, `0x80000000`, `0x80000001`) and `xgetbv(0)` manually against `std.arch.detect.detected_feature_mask()`, `is_x86_feature_detected(...)`, and all 14 `has_*()` helpers.
   - Verifies mandatory x86-64 baseline (`sse`, `sse2`), atomic cache idempotence across 8 queries, unknown/malformed feature rejection (`""`, `"AVX2"`, `"avx999"`, `"sse4.3"`, `"+avx2"`), implication DAG invariants, `OSXSAVE`/`XCR0` gating, and callee-saved `RBX` preservation across repeated `CPUID` calls.
2. **`multiversion_abi_and_semantics.ax` (`run`, `interp`/`native`/`native-O1`, computed exit `83` + exact bit-level `stdout`)**:
   - Exercises `@multiversion` clones across `f32x8` FMA, `f64x4` FMA (explicit trailing `"default"`), `i32x4` dot product, `i32x8` arithmetic, Win64 `>4`-argument stack-spill + vector `sret` boundary (`mv_win64_six_args`), interleaved SSE2 scalar `f64` state (`VZEROUPPER` & XMM ABI hygiene), and runtime-guarded `@target_feature("avx2,fma")` calls (`is_x86_feature_detected` and `has_avx2() && has_fma()`).
3. **`ui_target_feature_rejections.ax` & `ui_target_feature_valid.ax` (`ui`)**:
   - Negative cases (`AX_TARGET_FEATURE_MISMATCH`): unguarded calls (`sse4.1`, `avx2`, `avx2,fma`), partial feature mismatches (`sse4.1->sse4.2`, `avx->avx2`, `avx2->avx2,fma`, `bmi1->bmi2`), `else`-branch call, post-guard-scope call, wrong/partial runtime guards (`is_x86_feature_detected` and `has_avx`), closure inside runtime guard, unguarded `@target_feature` method call, and non-`unsafe` function-pointer coercion.
   - Positive cases: full implication DAG closure (`avx512f -> avx2 -> avx -> sse4.2 -> {sse4.1, popcnt} -> ssse3 -> sse3 -> sse2 -> sse`, `fma -> avx`, `bmi2 -> bmi1`), dominating `&&` and `has_*` guards, early-return `!is_x86_feature_detected` guard, `unsafe` block/fn/fn-ptr coercion, guarded method call, and closure inside `@target_feature` fn.
4. **`ui_multiversion_attr_errors.ax` (`ui`)**:
   - Rejects malformed `@target_feature` and `@multiversion` attributes (`AX_TARGET_INVALID_ATTRIBUTE`, `AX_TARGET_UNKNOWN_FEATURE`): non-function items, unknown/negated feature names, empty `@multiversion()`, duplicate normalized masks (`"avx2,fma"` vs `"fma,avx2"`), combining `@target_feature` + `@multiversion`, non-last `"default"`, and `"default"`-only.
5. **`e12_5_oracle.test` + `e12_5_oracle.py` (`exec`, `cache-inputs` declared)**:
   - **(A) Semantic equivalence (`ASIMD-74`, `REQ-SIMD-220`)**: verifies bit-identical `f32x8`/`f64x4`/`i32x4`/`i32x8`/Win64-6-arg outputs and exit `55` across `--interp-cpu-features={sse2, sse4.1, avx, avx2,fma, default}`, static `--target-feature=+avx2,+fma`, and native `-O0`/`-O1`, both with and without `use std.arch.detect`.
   - **(B) Simulated `CPUID`/`XGETBV` profiles (`AXS-CPU-021..023`)**: verifies exact `(mask, xcr0, leaf0.eax)` and `has_*`/`is_x86_feature_detected` consistency across `default_v3`, `sse2`, `sse4.1`, `sse4.2`, `bmi2`, `avx`, `avx2,fma`, `avx512f`, plus `AX_TARGET_UNKNOWN_FEATURE` on invalid `--interp-cpu-features`.
   - **(C) Oracle UB trap (`AXS-CPU-023` rule 3, `REQ-SIMD-218`)**: verifies `unsafe` call to `@target_feature("avx2,fma")` traps with exit `125` (`AX_UNSAFE_INTERP_UB`) under `sse2`, `sse4.1`, and `avx2` (missing `fma`), and returns `42` under `avx2,fma`.
   - **(D) Static dispatch resolution & machine-code checks (`ASIMD-75`, `AXS-CPU-005`, `AXS-CPU-033..034`)**: verifies MIR/LIR descending clone priority (`avx2_fma > avx2 > sse4_1 > default`), static dispatch elimination under `--target-feature=+avx2,+fma` (no `switchInt`/branch + runtime trap proof under `--interp-cpu-features=sse2`) and `--target-feature=+sse4.1`, reverse closure (`--target-feature=+avx2,+fma,-fma` preserves runtime dispatch), `VZEROUPPER` (`c5 f8 77`) in AVX2 clone, `CPUID` (`0f a2`) + `XGETBV` (`0f 01 d0`) in detector, and absence of implicit `CPUID` (`0f a2`) in ordinary functions.

## Files changed
- tests/conformance/p12/e12_5_multiversioning/cpuid_xgetbv_consistency.ax
- tests/conformance/p12/e12_5_multiversioning/e12_5_oracle.py
- tests/conformance/p12/e12_5_multiversioning/e12_5_oracle.test
- tests/conformance/p12/e12_5_multiversioning/multiversion_abi_and_semantics.ax
- tests/conformance/p12/e12_5_multiversioning/ui_multiversion_attr_errors.ax
- tests/conformance/p12/e12_5_multiversioning/ui_target_feature_rejections.ax
- tests/conformance/p12/e12_5_multiversioning/ui_target_feature_valid.ax

## Tests
All built and run inside `build-snap-T479/` with `build/axiomc2.exe` (`FIXED-POINT (O1) OK`, `sha256=4fd6f580cf218a0c5911f5769b27937a495d1585abd3baf5b7d3bf31b18b4f9f`, `STAGE0-GUARD OK`):
- `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --filter e12_5_multiversioning --no-cache -j 2 -v`: `TOTAL 10 PASS 10 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`).
- `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --smoke -j 2`: `TOTAL 54 PASS 54 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`).
- `python tools/archcheck.py`: `277 files scanned, 0 violations`.
- `python .claude/skills/axiom-tasks/scripts/reqcov.py --strict`: `COVERAGE OK` (0 gaps).
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`.
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T479`: clean (7 staged files, 0 refused).

## Spec deviations
none

## Follow-ups
none

STATUS: COMPLETE round=0
