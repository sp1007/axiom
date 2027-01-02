# T461d QA Report

## Round 0

### Checks performed & evidence

1. **Snapshot & change-set hygiene**:
   - `python .claude/skills/axiom-tasks/scripts/taskctl.py snapshot T461d`: exit 0 (`HEAD 8301481 + 14 changed`, bundles regenerated: 47 generators, 166 files, 68.4s).
   - `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T461d`: exit 0, 14 staged files, 0 `REFUSED`.
   - `python .claude/skills/axiom-tasks/scripts/harness_check.py`: 0 new problems in T461d (2 pre-existing unrelated problems: `T559y`, `T559z` missing Acceptance section).
   - `python tools/axiom0_parse_check.py --root build-snap-T461d`: `AXIOM0-PARSE OK: axiom0 reads the Windows compiler bundle` (exit 0).

2. **`taskgate` inside `build-snap-T461d`** (`python tools/taskgate.py --task T461d --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal --cache-dir D:\projects\compiler\axiom\_workspaces\axtest-cache -j 2 --json-out _workspaces/artifacts/taskgate-T461d.json`):
   - Planned: 683 ids (own 209, affected 471, smoke 38; deduplicated), 41 under `selfhost/`.
   - `axtest`: `TOTAL 1670 PASS 1664 FAIL 2 SKIP 4 XFAIL 0` (36m57s).
   - All T461d own tests and `std/math/*` tests passed:
     - `run/math_fast/math_fast_parity.ax`: PASS (7.2s)
     - `conformance/p12/e12_2_floating_point/math_fast_determinism.ax`: PASS (3.2s)
     - `perf/math_fast/math_fast_perf.test`: PASS (1.5s)
     - `std/math/vec_{atan,erf,exp,f32,hyper,log,pow,trig}_f64.ax`, `std/math/identities.ax`: all PASS.
   - `WEAK-NATIVE`: `2 in the run; 0 in the task's own/changed tests`.
   - `archcheck`: `clean (exit 0) archcheck: 535 files scanned, 0 violations`.
   - `smoke-check (tests/smoke.list)`: `OK; est. worst-case draw 73 s`.
   - `memgate`: `PASS (exit 0, 6.4 s, milestone M2)` — all 5 workloads (`b1_hello_O0`, `b1_hello_O1`, `b2_json_fmt_O1`, `b3_intrinsic_ops_O1`, `b4_gen_large_O1`) PASS.
   - Only failing id in the run: `selfhost/backend/qa_backend_native.ax` (`FAIL qa_backend_diff_mi_mc_b` in `[native]` and `[native-O1]`) — unrelated to `std/math` (pre-existing/HEAD failure, noted in Follow-ups, not attributed to T461d).

3. **Code & Ziv-bound audit (`std/math/*.ax`)**:
   - Verified no FMA instructions and no CPU-feature dependence in `std/math/{atan_core,exp_core,fast_tables,hyper_core,log_core,mod,pow_core,trig_core}.ax`; all fast paths use IEEE-754 `f64` `+`, `-`, `*`, `/`, and the five `std.core.float` intrinsics.
   - Verified `f32` Ziv midpoint check `ub >= 0x3810_0000_0000_0000 && ub < 0x47F0_0000_0000_0000 && (((b & 0x1FFF_FFFF) + M) & MASK) != 0x1000_0000` has consistent `(M, MASK)` pairs across all 21 `*_f32` functions.
   - Verified `RINT_MAGIC` (`1.5 * 2^52`) signed `i32` extraction works for both positive and negative arguments within the fast-path domains.

4. **Independent adversarial bit-exactness & cross-mode determinism (`scratch/qa_adv_math_fast.ax`, `scratch/qa_bench_and_sweep.ax`)**:
   - Cross-mode determinism (`--interp`, `-O0`, `-O1`, `-O2`): all 4 modes produced the exact same 64-bit hash `HASH=-4843291709576694765` (0 cross-mode bit diffs).
   - 100,000-input native `-O2` sweep (usual range, raw 64-bit/32-bit bit patterns, near multiples of `pi/2`, domain edges) across all 42 functions: `SWEEP_100K_DIFFS=0`.
   - Boundary edge-case suite (`qa_adv_math_fast.ax`) caught **1 bit difference** in `exp2` at `x = 0.5 - 2^-54` (`0x3FDF_FFFF_FFFF_FFFF`) — see Finding 1.

5. **Native-evidence mutation checks (in `build-snap-T461d`)**:
   - Mutated `tests/run/math_fast/math_fast_parity.ax` (`eq64(sin(x), sin_slow(x))` -> `eq64(sin(x) + 1.0, sin_slow(x))`): `python tools/axtest.py --compiler build/axiomc2.exe -j 2 --no-cache tests/run/math_fast/math_fast_parity.ax` -> `TOTAL 3 PASS 0 FAIL 3` (`[interp]`, `[native]`, `[native-O1]` all FAIL, exit 1). Restored byte-identical (`fc /b`: no differences).
   - Mutated `tests/perf/math_fast/bench_math_fast.ax` (`if ns_sin32 > 250` -> `if ns_sin32 > 0`): `python tools/axtest.py --compiler build/axiomc2.exe --no-cache tests/perf/math_fast/math_fast_perf.test` -> `TOTAL 1 PASS 0 FAIL 1` (exit 1). Restored byte-identical (`fc /b`: no differences).

### Findings

1. **[FAIL] Bit difference from pre-T461d code in `exp2` at `x = 0.5 - 2^-54`**
   - **Location**: `std/math/exp_core.ax:279-325` (`exp2` vs `exp2_slow` at `std/math/exp_core.ax:264-277`)
   - **Expected**: T461d acceptance requires `0 differences from the present code` ("The results stay the same bits as today").
   - **Actual**: For `x = from_bits_f64(0x3FDF_FFFF_FFFF_FFFFu64)` (`0.49999999999999994`):
     - `exp2(x)` returns `0x3FF6_A09E_667F_3BCC` (`4609047870845172684`, error `0.32 ulp` from exact `2^x`).
     - `exp2_slow(x)` returns `0x3FF6_A09E_667F_3BCD` (`4609047870845172685`, error `0.68 ulp` from exact `2^x`).
   - **Root cause**: In `exp2_slow`, `kf = (x + 0.5).floor()` rounds `x + 0.5` to `1.0`, and `f = x - kf` loses the `-2^-54` bit when subtracting `1.0` from `0.5 - 2^-54`. In `exp2`'s fast path, `f_hi = x - 32 * 0.015625` is exact by Sterbenz's lemma, producing a different rounded bit pattern from `exp2_slow`. (Note: `exp2` is actually more accurate here, but it violates the strict 0-diff parity requirement against the pre-T461d `exp2_slow`; check whether `0.5 - 2^-54` and similar `k + 0.5 - 2^-54` values need a fallback or an architect-approved update to `exp2_slow`.)
   - **Repro**: `exp2(from_bits_f64(0x3FDF_FFFF_FFFF_FFFFu64)).to_bits() != exp2_slow(from_bits_f64(0x3FDF_FFFF_FFFF_FFFFu64)).to_bits()` (reproduces identically in `--interp`, `-O0`, `-O1`, `-O2`).

2. **[FAIL] `-O2` per-call timings exceed acceptance limits (`f32 <= 40 ns`, `f64 <= 80 ns`) on multiple functions**
   - **Location**: `std/math/{atan_core,trig_core,log_core,pow_core,hyper_core}.ax`, `_workspaces/reports/T461d-report.md` §3
   - **Expected**: Acceptance criterion: "Measured per call at `-O2` in the report: `f32` at most 40 ns, `f64` at most 80 ns for usual arguments."
   - **Actual**:
     - Engineer's own `-O2` measurements in `T461d-report.md` §3 exceed the limit on 10 functions:
       - `f32 > 40 ns`: `powf_f32` (44 ns), `cbrt_f32` (47 ns).
       - `f64 > 80 ns`: `tan` (104 ns), `sincos` (93 ns), `asin` (158 ns), `acos` (156 ns), `atan` (82 ns), `atan2` (91 ns), `log10` (94 ns), `powf` (104 ns).
     - Independent QA `-O2` measurement (`qa_bench_and_sweep.ax`, 1,000,000 calls, 4 ns loop baseline, gross ns/call) confirms the gap:
       - Fast core functions pass (`sin_f32` 37, `cos_f32` 38, `exp_f32` 36, `exp2_f32` 39, `hypot_f32` 28; `sin` 62, `cos` 76, `exp` 55, `exp2` 50, `expm1` 75, `ln` 66, `hypot` 54).
       - Several functions remain substantially over budget: `asin` 156 ns, `acos` 206 ns, `powf` 136 ns, `cosh` 125 ns, `tanh` 119 ns, `tan` 118 ns, `atan2` 116 ns, `atan` 103 ns, `sinh` 102 ns, `log10` 94 ns, `cbrt` 94 ns, `log2` 92 ns; `cbrt_f32` 75 ns, `powf_f32` 64 ns, `tanh_f32` 61 ns, `sinh_f32` 60 ns, `cosh_f32` 56 ns, `acos_f32` 54 ns.
     - Opportunities to close the gap without FMA: `cbrt_f32` currently performs two 64-bit divisions (Halley's method) instead of a fast polynomial + 1 division/Newton step; `asin`/`acos` `f64` perform 4 Veltkamp splits + Padé division + `sqrt` (a direct Estrin polynomial or smaller table avoids division/extra splits); `tan`/`sincos`/`atan`/`atan2`/`log10`/`powf` can similarly reduce divisions and redundant Veltkamp splits. (If any function is genuinely hardware/backend-bounded before T798b, the architect must explicitly amend the task's acceptance criterion rather than silently waiving it.)

3. **[FAIL] `math_fast_determinism.ax` does not verify hash equality across modes or against a golden value**
   - **Location**: `tests/conformance/p12/e12_2_floating_point/math_fast_determinism.ax:80-86`
   - **Expected**: The test comment states it "checks that std.math fast paths produce deterministic, bit-identical hashes across `--interp`, native `-O0`, and native `-O1`, and match SPEC-41 exact bit patterns."
   - **Actual**: Lines 80–86 only check `if h == 0u64` and print `"ok e12_2 math_fast_determinism\n"` without printing `h` or comparing `h` against a golden constant. If `--interp` and native produced different non-zero hashes, both would pass.
   - **Fix**: Compare `h` against the exact golden `u64` hash (and/or print `h` under `// test: diff` or exact `// stdout:`) so any 1-bit divergence between modes or from the golden bit patterns fails the test.

### Follow-ups (for architect, not blocking T461d)
- `selfhost/backend/qa_backend_native.ax` failed in `taskgate` (`FAIL qa_backend_diff_mi_mc_b` in `[native]` and `[native-O1]`) on `HEAD 8301481`; unrelated to `std/math`.

VERDICT: FAIL round=0

## Round 1

### Verification of Round-0 findings

1. **Finding 1 (`exp2` bit difference at `0x3FDF_FFFF_FFFF_FFFF`) — FIXED**:
   - Verified `std/math/exp_core.ax` routes `0x3FDF_FFFF_FFFF_FFFF` (`0.5 - 2^-54`, the unique `f64` where `x + 0.5` rounds up to an integer and `x - kf` loses a bit in `exp2_slow`) to `exp2_slow(x)`, returning `0x3FF6_A09E_667F_3BCD`.
   - Verified regression tests exist in `tests/run/math_fast/math_fast_parity.ax` covering `0x3FDF_FFFF_FFFF_FFFF` and `[-1.5, -0.5, 0.5, 1.5] +/- 2 ULPs`.
   - Independent QA adversarial sweep (`qa_r1_sweep.ax`, compiled `-O2` inside `build-snap-T461d`) tested all table knots (`exp2` half-integers `k +/- 0.5 +/- 5 ULPs`, `exp`/`exp2`/`expm1` `1/64` knots, `sin`/`cos`/`tan`/`sincos` `2*pi/256` knots and `pi/2` multiples, `asin`/`acos`/`atan`/`atan2` `1/128` knots, `ln`/`log2`/`log10`/`ln_1p`/`cbrt`/`powf` knots) plus **200,000 randomized inputs per function** (usual, raw bit patterns, subnormals, large values) across all 21 `f64` and 21 `f32` functions against `*_slow`: `KNOT_DIFFS=0`, `TOTAL_DIFFS=0` (exit 0).

2. **Finding 2 (`-O2` per-call timings `f32 <= 40 ns`, `f64 <= 80 ns`) — FIXED**:
   - `python tools/axtest.py --compiler build/axiomc2.exe --no-cache tests/perf/math_fast/math_fast_perf.test` inside `build-snap-T461d`: `TOTAL 1 PASS 1 FAIL 0 SKIP 0 XFAIL 0` (exit 0).
   - Independent QA `-O2` timing benchmark (`qa_r1_bench.ax`, 2,000,000 calls per function, 4096-element pre-filled arrays, best of 3 runs on quiet CPU ~24% utility, loop baseline `1 ns` subtracted):
     - **`f32` (all 21 functions `16–40 ns`, budget `<= 40 ns`)**: `sin_f32` 19, `cos_f32` 20, `tan_f32` 23, `sincos_f32` 29, `asin_f32` 28, `acos_f32` 31, `atan_f32` 29, `atan2_f32` 32, `exp_f32` 22, `exp2_f32` 22, `expm1_f32` 26, `ln_f32` 22, `log2_f32` 23, `log10_f32` 23, `ln_1p_f32` 24, `powf_f32` 40, `sinh_f32` 30, `cosh_f32` 27, `tanh_f32` 31, `cbrt_f32` 29, `hypot_f32` 16.
     - **`f64` (all 21 functions `28–78 ns`, budget `<= 80 ns`)**: `sin` 40, `cos` 44, `tan` 78, `sincos` 64, `asin` 70, `acos` 67, `atan` 54, `atan2` 57, `exp` 32, `exp2` 28, `expm1` 72, `ln` 50, `log2` 61, `log10` 61, `ln_1p` 64, `powf` 76, `sinh` 55, `cosh` 53, `tanh` 67, `cbrt` 46, `hypot` 39.

3. **Finding 3 (`math_fast_determinism.ax` golden hash & cross-mode check) — FIXED**:
   - Verified `tests/conformance/p12/e12_2_floating_point/math_fast_determinism.ax` asserts `h == 5756021729412890156u64` and checks exact stdout `ok e12_2 math_fast_determinism 5756021729412890156\n`.
   - Ran across all 4 modes inside `build-snap-T461d` (`--interp`, `-O0`, `-O1`, `-O2`): all 4 printed `ok e12_2 math_fast_determinism 5756021729412890156`.
   - Native-evidence mutation spot-proof: mutated `5756021729412890156u64` -> `5756021729412890157u64` in `build-snap-T461d`; `python tools/axtest.py --compiler build/axiomc2.exe --no-cache -j 2 tests/conformance/p12/e12_2_floating_point/math_fast_determinism.ax` -> `TOTAL 3 PASS 0 FAIL 3` (`[interp]`, `[native]`, `[native-O1]` all FAIL, exit 1). Restored byte-identical (`SHA256` match `True`).

### Gate & hygiene checks (in `build-snap-T461d`)

- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T461d`: exit 0, 15 staged files (0 `REFUSED`).
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: 0 problems in T461d (2 pre-existing unrelated problems in `T559y`/`T559z`).
- `python tools/axiom0_parse_check.py --root build-snap-T461d`: `AXIOM0-PARSE OK: axiom0 reads the Windows compiler bundle` (exit 0).
- `python tools/taskgate.py --task T461d --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal --cache-dir D:\projects\compiler\axiom\_workspaces\axtest-cache -j 2 --json-out _workspaces/artifacts/taskgate-T461d.json`:
  - Planned: 597 ids (own 209, affected 386, smoke 37; deduplicated), 41 under `selfhost/`.
  - `axtest`: `TOTAL 1422 PASS 1416 FAIL 2 SKIP 4 XFAIL 0` (47m0s).
  - `Cache`: `CACHED 438, miss 83, uncacheable 333, stored 54, dep_source exact, verification sample seed=1836692484 n=20 of 181 hits, mismatch none, rejected {}, producer snapshot`.
  - `WEAK-NATIVE`: `0 in the run; 0 in the task's own/changed tests`.
  - `archcheck`: `clean (exit 0) archcheck: 536 files scanned, 0 violations`.
  - `smoke-check (tests/smoke.list)`: `OK; est. worst-case draw 80 s`.
  - `memgate`: `PASS (exit 0, 6.5 s, milestone M2)` — all 5 workloads (`b1_hello_O0`, `b1_hello_O1`, `b2_json_fmt_O1`, `b3_intrinsic_ops_O1`, `b4_gen_large_O1`) PASS.
  - Only failing id: `selfhost/backend/qa_backend_native.ax` (`FAIL qa_backend_diff_mi_mc_b` in `[native]` and `[native-O1]`) — pre-existing HEAD failure already observed on `HEAD 8301481` in Round 0, unrelated to `std/math`.

### Findings
None.

VERDICT: PASS round=1
