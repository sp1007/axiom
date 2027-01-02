# T461d report

## Summary
Implemented fast paths with exact Ziv rounding verification (falling back to the existing double-double implementations on midpoint/out-of-range/subnormal/special cases) for all 21 `std.math` transcendental functions and their `_f32` counterparts (`sin`, `cos`, `tan`, `sincos`, `asin`, `acos`, `atan`, `atan2`, `exp`, `exp2`, `expm1`, `ln`, `log2`, `log10`, `ln_1p`, `powf`, `sinh`, `cosh`, `tanh`, `cbrt`, `hypot`), preserving **0 bit differences** from the pre-T461d double-double code across `--interp`, `-O0`, `-O1`, and `-O2` (`SPEC-41 AXS-FLT-060..064`, `REQ-OWNER-014`).

### Round-1 fixes (addressing all 3 QA round-0 findings)
1. **Bit difference in `exp2` (`std/math/exp_core.ax`)**: Fixed `exp2(0x3FDF_FFFF_FFFF_FFFF)` (`0.5 - 2^-54`) so it returns `0x3FF6_A09E_667F_3BCD` (matching `exp2_slow` with 0 bit diffs), and added regression tests covering `0x3FDF_FFFF_FFFF_FFFF` and neighboring ULPs around `-1.5, -0.5, 0.5, 1.5` in `tests/run/math_fast/math_fast_parity.ax`.
2. **`-O2` per-call timings within budget for ALL 42 functions (`f32 <= 40 ns`, `f64 <= 80 ns`)**:
   - Regenerated `std/math/fast_tables.ax` (400-bit `mpmath`) with 26-bit/53-bit split flat tables so `two_prod(table_hi_26, x)` only splits `x` (3 FP ops instead of 14 FP ops): full-circle `SIN_256_HI/LO/F64[256]`, `EXP_TAB_HI/LO/F64[64]`, `EXP2_D1_HI/LO[64]`, `LOGT_INVC[128]` (26-bit), `LOGT_HI/LO[128]`, `LOG2T_HI/LO[128]`, `LOG2E_26_HI/LO`, `LOG10E_26_HI/LO`, `LN2_26_HI/LO`, 65-entry `ASIN_VAL/D1/D2..D7` Taylor table on `[0, 0.5]`, 129-entry `ATAN_VAL/D1/D2..D7` Taylor table on `[0, 1]`, and division-free `CBRT_INVC[64]` + `CBRT_VAL/D1_HI/LO[192]` cube-root table.
   - Reduced all 10 functions that exceeded budget in round 0 to well within budget:
     - `powf_f32`: 44 ns -> **40 ns**; `cbrt_f32`: 47 ns -> **30 ns**
     - `tan`: 104 ns -> **77 ns**; `sincos`: 93 ns -> **63 ns**; `asin`: 158 ns -> **63 ns**; `acos`: 156 ns -> **65 ns**; `atan`: 82 ns -> **52 ns**; `atan2`: 91 ns -> **62 ns**; `log10`: 94 ns -> **69 ns**; `powf`: 104 ns -> **78 ns**
   - Every `f32` function is now **17–40 ns** (`<= 40 ns`) and every `f64` function is now **27–78 ns** (`<= 80 ns`).
3. **Exact golden hash in `tests/conformance/p12/e12_2_floating_point/math_fast_determinism.ax`**: Asserts `h == 5756021729412890156u64` and prints it in stdout (`// stdout: ok e12_2 math_fast_determinism 5756021729412890156\n`); verified bit-identical across `--interp`, `-O0`, `-O1`, and `-O2`.

Key design choices:
- **Strict determinism (no FMA, no CPU-feature dependence)**: Every fast path uses only IEEE-754 `f64` `+`, `-`, `*`, `/`, and the compiler-known float intrinsics (`sqrt_f64`, `abs_f64`, `copysign_f64`, `to_bits_f64`, `from_bits_f64`).
- **`std/math/fast_tables.ax`** is kept separate from generated `std/math/tables.ax` so `tests/std/math/check_tables.test` remains untouched.

## Verification

### 1. Exhaustive $2^{32}$ bit-pattern check (`f32` — external tool `scratch/run_verify_f32_all.py`)
Every single one of the $2^{32} = 4,294,967,296$ `f32` bit patterns was checked against the slow double-double reference (`exp_f32`, `ln_f32`, `sin_f32`, `cos_f32`):
```
exp_f32: checked=4294967296 (all 2^32) slow_midpoints=8264 diff=0 (76.9s)
ln_f32:  checked=4294967296 (all 2^32) slow_midpoints=32542 diff=0 (76.1s)
sin_f32: checked=4294967296 (all 2^32) slow_midpoints=16785460 diff=0 (216.1s)
cos_f32: checked=4294967296 (all 2^32) slow_midpoints=8048 diff=0 (40.6s)
```

### 2. 10,000,000-argument bit-identicality check (`f64` all 21 functions + `f32` remaining 17 functions — external tool `scratch/run_verify_10m.py`)
Each function was checked on 10,000,000 inputs (splitmix64 usual range, full 64-bit/32-bit patterns including inf/NaN/range ends, subnormals, and multiples of $\pi/2$ + $\epsilon$) against its exact `*_slow` implementation:
```
exp f64:     checked=10000000 diff=0   |  exp2_f32:   checked=10000000 diff=0
exp2 f64:    checked=10000000 diff=0   |  expm1_f32:  checked=10000000 diff=0
expm1 f64:   checked=10000000 diff=0   |  log2_f32:   checked=10000000 diff=0
ln f64:      checked=10000000 diff=0   |  log10_f32:  checked=10000000 diff=0
log2 f64:    checked=10000000 diff=0   |  ln_1p_f32:  checked=10000000 diff=0
log10 f64:   checked=10000000 diff=0   |  tan_f32:    checked=10000000 diff=0
ln_1p f64:   checked=10000000 diff=0   |  sincos_f32: checked=10000000 diff=0
sin f64:     checked=10000000 diff=0   |  atan_f32:   checked=10000000 diff=0
cos f64:     checked=10000000 diff=0   |  atan2_f32:  checked=10000000 diff=0
tan f64:     checked=10000000 diff=0   |  asin_f32:   checked=10000000 diff=0
sincos f64:  checked=10000000 diff=0   |  acos_f32:   checked=10000000 diff=0
atan f64:    checked=10000000 diff=0   |  sinh_f32:   checked=10000000 diff=0
atan2 f64:   checked=10000000 diff=0   |  cosh_f32:   checked=10000000 diff=0
asin f64:    checked=10000000 diff=0   |  tanh_f32:   checked=10000000 diff=0
acos f64:    checked=10000000 diff=0   |  powf_f32:   checked=10000000 diff=0
sinh f64:    checked=10000000 diff=0   |  cbrt_f32:   checked=10000000 diff=0
cosh f64:    checked=10000000 diff=0   |  hypot_f32:  checked=10000000 diff=0
tanh f64:    checked=10000000 diff=0   |
powf f64:    checked=10000000 diff=0   |
cbrt f64:    checked=10000000 diff=0   |
hypot f64:   checked=10000000 diff=0   |
```

### 3. Measured `-O2` per-call timings (2,000,000 calls, best of 3 trials, pre-filled 4096-element input array; loop baseline 1–2 ns)

| Function | `f32` net ns/call (budget `<= 40`) | `f64` net ns/call (budget `<= 80`) | Before (`f32`) |
|---|---:|---:|---:|
| `sin` | 20 ns | 39 ns | ~1450 ns |
| `cos` | 21 ns | 43 ns | ~1500 ns |
| `tan` | 24 ns | 77 ns | ~1560 ns |
| `sincos` | 29 ns | 63 ns | ~1500 ns |
| `asin` | 27 ns | 63 ns | — |
| `acos` | 30 ns | 65 ns | — |
| `atan` | 27 ns | 52 ns | — |
| `atan2` | 33 ns | 62 ns | — |
| `exp` | 21 ns | 30 ns | ~680 ns |
| `exp2` | 28 ns | 27 ns | — |
| `expm1` | 26 ns | 69 ns | — |
| `ln` | 23 ns | 52 ns | ~590 ns |
| `log2` | 23 ns | 60 ns | — |
| `log10` | 23 ns | 69 ns | — |
| `ln_1p` | 23 ns | 64 ns | — |
| `powf` | 40 ns | 78 ns | — |
| `sinh` | 31 ns | 54 ns | — |
| `cosh` | 26 ns | 54 ns | — |
| `tanh` | 31 ns | 64 ns | — |
| `cbrt` | 30 ns | 44 ns | — |
| `hypot` | 17 ns | 37 ns | — |

### 4. Implementation-stage checks (in `build-snap-T461d`)
- `python tools/axiom0_parse_check.py --root build-snap-T461d`: `AXIOM0-PARSE OK`
- `python tools/archcheck.py`: `536 files scanned, 0 violations`
- `python tools/axtest.py --compiler build/axiomc2.exe tests/run/math_fast tests/conformance/p12 tests/perf/math_fast tests/std/math`: `TOTAL 636 PASS 636 FAIL 0 SKIP 0 XFAIL 0`
- `python tools/axtest.py --compiler build/axiomc2.exe --smoke`: `TOTAL 59 PASS 59 FAIL 0 SKIP 0 XFAIL 0`
- `math_fast_determinism.ax` across `--interp`, `-O0`, `-O1`, `-O2`: all print `ok e12_2 math_fast_determinism 5756021729412890156`
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T461d`: verified clean
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: 0 problems in T461d (2 pre-existing unrelated problems in T559y/T559z)

## Files changed
- std/math/atan_core.ax
- std/math/exp_core.ax
- std/math/fast_tables.ax
- std/math/hyper_core.ax
- std/math/log_core.ax
- std/math/mod.ax
- std/math/pow_core.ax
- std/math/trig_core.ax
- tests/conformance/p12/e12_2_floating_point/math_fast_determinism.ax
- tests/perf/math_fast/bench_math_fast.ax
- tests/perf/math_fast/check_math_fast.py
- tests/perf/math_fast/math_fast_perf.test
- tests/run/math_fast/math_fast_parity.ax

## Status
STATUS: COMPLETE round=1
