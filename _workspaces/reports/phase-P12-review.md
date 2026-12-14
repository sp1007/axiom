# Phase Review — `P12-numeric-floating-point-simd` (Numeric, Floating Point & SIMD)

## Tóm tắt

Báo cáo thẩm định tại cổng phase `T312` (QA) trên snapshot sạch `build-snap-T312` (HEAD `dd1c4a8d`, trình biên dịch `axiomc2.exe` dựng lại đầy đủ 3 tầng `--stage 3` đạt điểm bất động O1 `B==C`, kích thước `11,618,304` byte, sha256 `4fd6f580cf218a0c5911f5769b27937a495d1585abd3baf5b7d3bf31b18b4f9f`).

1. **Phase 12 đạt mọi tiêu chí thoát (`E12.1`–`E12.5`)**: cả 56 task phụ thuộc của `T312` đều ở trạng thái `done`. Chạy toàn bộ bộ kiểm định P12 (`tests/conformance/p12/**` và `tests/run/numeric/mixed_expr_matrix/**`) với `--no-cache -j 2`: **209 test ID / 565 kết quả = 565/565 PASS, `FAIL 0`, `SKIP 0`, `XFAIL 0`, `WEAK-NATIVE 0`**, đồng nhất giữa MIR interpreter oracle, `native` và `native-O1`.
2. **Chứng minh bằng chứng native sống (mutation spot-proof)**: thử đột biến kỳ vọng `exit: 83` → `84` trên `e12_5_multiversioning/multiversion_abi_and_semantics.ax` trong snapshot → FAIL đồng thời ở cả 3 chế độ (`interp`, `native`, `native-O1`), sau đó khôi phục nguyên byte.
3. **Toàn bộ suite trên `axiomc2.exe`** (kể cả 108 ID / 219 kết quả `tests/selfhost/**`): **4,160 ID / 8,730 kết quả = `PASS 8694 FAIL 2 SKIP 34 XFAIL 0`**. Cả 2 FAIL đều là lỗi tải máy/dao động bộ định thời Windows ngoài phạm vi P12 và **PASS 100% khi chạy lại một mình** (`-j 1 --no-cache --timeout-scale 6`):
   - `selfhost/stage1/stage1_bootstrap.test`: hết giờ `STAGE1 step4 timed out after 900 s (scale 1)` khi chạy song song `-j 2` trên máy chia sẻ; chạy riêng đạt `TOTAL 1 PASS 1` (5m12s, `WEAK-NATIVE 0`).
   - `run/async/oracle_aio_wait/timeout_zero_and_positive.ax`: `tpos_waited=0` ở chế độ `native` do dao động nhịp timer Windows khi gọi `aio_wait(..., 5_000_000i64)` kiểm tra `>= 1 ms`; chạy riêng đạt `TOTAL 3 PASS 3` (`WEAK-NATIVE 0`).
   Không còn ID lỗi nào ngoài `_workspaces/baseline-failures.txt` (trống). Các canary T134 (`assert_false.ax`, `panic_abort.ax`, `unknown_intrinsic.ax`) và `run/str/hello.ax` (`Xin chào thế giới`) đều PASS.
4. **Kiểm định quản trị và truy vết yêu cầu**:
   - `reqcov.py --phase P12-numeric-floating-point-simd`: **337 yêu cầu đều `done`**, 0 yêu cầu chưa hoàn thành.
   - `reqcov.py --strict`: `requirements: 32311`, `gaps: 0`, `COVERAGE OK`.
   - `tools/archcheck.py` (trong snapshot): `277 files scanned, 0 violations`.
   - `harness_check.py`: `HARNESS OK`.

Kết luận: **ĐẠT (PASS)** — Phase 12 hoàn tất mọi tiêu chí thoát theo `spec/ROADMAP.md` §3 và quy tắc cổng R9. Ghi nhận 2 đề xuất không chặn ở mục 5 (gỡ 2 dòng `// native-after: T472` cũ trong `tests/typeck/simd/const_selector/` và tăng biên chịu dao động timer của `timeout_zero_and_positive.ax`).

---

## 1. Scope and inputs

- **Dependencies**: all 56 `depends` of `T312` verified present in `_workspaces/tasks/done/`: `T212`, `T450`–`T472`, `T473a`–`T473d`, `T474`–`T484`, `T498e`–`T498g`, `T499b`–`T499c`, `T423h`, `T458a`–`T458b`, `T493a`, `T464a`, `T454a`–`T454c`, `T468a`, `T472a`–`T472c`.
- **Specs**: `spec/ROADMAP.md`, `spec/SPEC-40-integers.md`, `spec/SPEC-41-floating-point.md`, `spec/SPEC-42-simd.md`, `spec/SPEC-43-simd-backend.md`, `spec/SPEC-44-cpu-features-multiversioning.md`.
- **Snapshot**: `python .claude/skills/axiom-tasks/scripts/taskctl.py snapshot T312` → `build-snap-T312` on HEAD `dd1c4a8d` (`47 generator(s), 163 file(s)` regenerated in 32.5s).
- **Compiler under test**: built inside `build-snap-T312` via `python tools/build_axiomc.py --out build --stage 3`:
  - `INPUTS: 314 source files hashed in 0.12s (sources e9c31c0218c62f4e)`
  - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 4fd6f580cf218a0c5911f5769b27937a495d1585abd3baf5b7d3bf31b18b4f9f` (11,618,304 bytes, seeded `B==C`)
  - `STAGE0-GUARD OK: axiomc1 and B produced byte-identical .exe on 6 smoke program(s) (O1, incl. Xin chào thế giới)`
  - `BUILD-AXIOMC OK`

## 2. Epic exit criteria (`spec/ROADMAP.md` §3 P12)

Command (inside `build-snap-T312`):
`python tools/axtest.py --compiler build/axiomc2.exe --no-cache -j 2 --exclude-requires axiom0-internal --baseline _workspaces/baseline-failures.txt --json conformance/p12 run/numeric/mixed_expr_matrix`
(JSON saved to `_workspaces/artifacts/T312-p12.json`)

Result: `TOTAL 565 PASS 565 FAIL 0 SKIP 0 XFAIL 0`, `BASELINE OK`, `weak_native: 0` (14m23s).

| Epic | Exit criterion | Evidence (`--no-cache`, `axiomc2.exe`) | Result |
|---|---|---|---|
| **E12.1** Integers (`T450`–`T455`, `T454a`–`c`) | 128-bit & saturating/wrapping/checked/bit/conversion/endian conformance | `conformance/p12/e12_1_integers`: 172 IDs (150 `run` × 3 modes + 22 `ui`) covering `i8`–`i128`, `u8`–`u128`, `isize`/`usize`, arithmetic, bits, boundaries, wrapping/saturating, `prog/std_{consistency,convert,endian}` | **472/472 PASS** |
| **E12.2** Floating point & `REQ-OWNER-007` (`T456`–`T462`, `T480`, `T458a`–`b`) | Complex mixed-type expression matrix Patterns A–D + IEEE-754 float / XMM ABI / `std.math` conformance | `conformance/p12/e12_2_floating_point`: 5 `run` IDs (`fmt_parse_roundtrip`, `nan_signed_zero_subnormal`, `rounding_and_sat_casts`, `std_math_accuracy`, `win64_xmm_abi_stress`) × 3 modes = 15 PASS; `run/numeric/mixed_expr_matrix`: 3 IDs (`patterns_abcd.ax` × 3 modes + `mir_matrix_golden.test` + `mir_matrix_selftest.test`) = 5 PASS | **15/15 + 5/5 PASS** |
| **E12.3** Portable SIMD (`T463`–`T468`, `T464a`, `T468a`) | Portable `Vector<T, N>` / `Mask<N>` / `TensorView` conformance | `conformance/p12/e12_3_simd_vectors`: 9 `run` IDs (`widths_and_types`, `int_arith_overflow_families`, `float_ieee754_and_reductions`, `shuffle_cast_bitcast`, `masked_gather_scatter`, `tensor_and_matrix_views`, `panic_lane_{div_zero,overflow,shift_oob}`) × 3 modes | **27/27 PASS** |
| **E12.4** SIMD backend (`T469`–`T474`, `T472a`–`c`, `T473a`–`d`) | SSE2/AVX2/FMA differential interp/native vector conformance | `conformance/p12/e12_4_simd_backend`: 12 IDs (10 `run` × 3 modes: `avx2_cli_differential`, `byte_histogram`, `dot_product_widths`, `edge_cases_differential`, `encoding_kernels`, `fir_filter`, `masked_gather_scatter`, `matmul_4x4`, `nontemporal_prefetch_fence`, `rgba_alpha_blend`, `win64_abi_xmm_vzeroupper_stress` + 1 `ui` `arch_intrinsic_requires_unsafe_ui.ax` + 1 oracle `encoding_and_hygiene.test`) | **32/32 PASS** |
| **E12.5** CPU features & multiversioning (`T475`–`T479`) | CPU feature detection & `@multiversion` dispatcher conformance | `conformance/p12/e12_5_multiversioning`: 8 IDs (3 `run` × 3 modes: `cpuid_xgetbv_consistency`, `multiversion_abi_and_semantics`, `qa_nested_mv_and_inliner_boundary` + 4 `ui` + 1 oracle `e12_5_oracle.test`) | **14/14 PASS** |

### Native-evidence verification
- `weak_native: 0` across all 565 P12 results.
- **Mutation spot-proof** (inside `build-snap-T312` only): mutated `// exit: 83` → `// exit: 84` in `tests/conformance/p12/e12_5_multiversioning/multiversion_abi_and_semantics.ax`, ran `python tools/axtest.py --compiler build/axiomc2.exe --no-cache -j 1 conformance/p12/e12_5_multiversioning/multiversion_abi_and_semantics.ax`:
  - `FAIL ... [interp]: exit code 83, expected 84`
  - `FAIL ... [native]: exit code 83, expected 84`
  - `FAIL ... [native-O1]: exit code 83, expected 84`
  - `TOTAL 3 PASS 0 FAIL 3 SKIP 0 XFAIL 0` (`MUT_RC=1`), restored byte-identically (`RESTORED_EXACT=True`).
- **T134 canaries & canonical UTF-8 test** (verified PASS inside the full suite):
  - `run/intrinsics/assert_false.ax`: PASS (`interp`, `native`, `native-O1`)
  - `run/intrinsics/panic_abort.ax`: PASS (`interp`, `native`, `native-O1`)
  - `ui/intrinsics/unknown_intrinsic.ax`: PASS
  - `run/str/hello.ax` (`Xin chào thế giới`): PASS (`interp`, `native`, `native-O1`)

## 3. Full suite run (snapshot `build-snap-T312`)

Command (inside `build-snap-T312`):
`python tools/axtest.py --compiler build/axiomc2.exe -j 2 --baseline _workspaces/baseline-failures.txt --exclude-requires axiom0-internal --cache-dir ../_workspaces/artifacts/axtest-cache --json`
(JSON saved to `_workspaces/artifacts/T312-full.json`; duration 3h41m26s)

- **Summary**: `4,160` test IDs / `8,730` results → `PASS 8694 FAIL 2 SKIP 34 XFAIL 0` (`xpass 0`, `crash 0`, `timeout 0`, `cache mismatch: []`).
- **Selfhost subset**: `108` IDs / `219` results → `PASS 217`, `SKIP 1` (`requires axiom0-internal`), `FAIL 1` (`selfhost/stage1/stage1_bootstrap.test`, load timeout).
- **SKIP breakdown (34)**:
  - `30`: `requires axiom0-internal (excluded for this compiler)` (expected for `axiomc2.exe`)
  - `4`: `native after T472` (`tests/typeck/simd/const_selector/{const_array_selector,folded_expr_selector}.ax` × `native`, `native-O1`; see §5.1).
- **Solo re-runs of the 2 failures** (per `axiom-qa.md` load-related timeout/contention protocol, inside `build-snap-T312`):
  1. `selfhost/stage1/stage1_bootstrap.test`: failed in parallel run with `STAGE1 step4 timed out after 900 s (scale 1)`. Re-run alone with `python tools/axtest.py --compiler build/axiomc2.exe --no-cache -j 1 --timeout-scale 6 selfhost/stage1/stage1_bootstrap.test` → **`TOTAL 1 PASS 1 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`** (5m12s).
  2. `run/async/oracle_aio_wait/timeout_zero_and_positive.ax`: failed in parallel run in `native` mode with `stdout differs at byte 84: expected tpos_waited=1, actual tpos_waited=0` (Windows `GetQueuedCompletionStatus` with a 5 ms timeout can wake up on an imminent 15.6 ms system clock tick in `< 1 ms`). Re-run alone with `python tools/axtest.py --compiler build/axiomc2.exe --no-cache -j 1 --timeout-scale 6 run/async/oracle_aio_wait/timeout_zero_and_positive.ax` → **`TOTAL 3 PASS 3 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`** (15s).
- **Regressions outside `_workspaces/baseline-failures.txt`**: **0**.

## 4. Governance and traceability checks

- `python .claude/skills/axiom-tasks/scripts/reqcov.py --phase P12-numeric-floating-point-simd`: exit 0, 337 requirements mapped to P12, 0 non-`done`.
- `python .claude/skills/axiom-tasks/scripts/reqcov.py --strict`: exit 0, `requirements: 32311`, `v1-core implemented=5864`, `v1-full implemented=7382 planned=1451`, `post-v1 epic=17521 planned=93`, `gaps: 0`, `COVERAGE OK`.
- `python tools/archcheck.py` (in `build-snap-T312`): exit 0, `archcheck: 277 files scanned, 0 violations`.
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: exit 0, `HARNESS OK`.

## 5. Non-blocking follow-ups for the architect

1. **Stale `// native-after: T472` directives (2 files outside T312 `paths:`)**: `tests/typeck/simd/const_selector/const_array_selector.ax:4` and `tests/typeck/simd/const_selector/folded_expr_selector.ax:4` (added by `T464a` after `T472` was already `done`) still carry `// native-after: T472`, causing 4 SKIPs in the full suite. Direct probe with `build/axiomc2.exe run --std-root std` inside `build-snap-T312` confirmed both already compile and pass natively with exact expected output and exit 0. Recommend removing those two stale lines in a small cleanup task.
2. **Windows timer-tick jitter in `tests/run/async/oracle_aio_wait/timeout_zero_and_positive.ax:42-43`**: `aio_wait(r, ..., 5_000_000i64)` (5 ms) checks `monotonic_ns() - s1 >= 1_000_000u64` (1 ms). On Windows with default 15.6 ms timer resolution, a 5 ms `GetQueuedCompletionStatus` wait can return in `< 1 ms` when the next tick is imminent. Raising the wait timeout (e.g. `25_000_000i64` / 25 ms) would eliminate this rare host-timer flake.
