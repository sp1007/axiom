# T472a report — exact vector `fma` without the `fma` feature (ADR-0060 D1)

## Mechanism chosen
ADR-0060 D1 option (c), the MIR-level lowering. The ADR's fallback (inline machine code) was **not** needed.

- `compiler/mir/builder.ax` `mb_try_build_simd_fma_soft` (called first in `mb_try_build_simd_call`): a
  `simd_fma` (shape TERN, op FMA) whose result is a float `Vector` (f32 or f64 lanes) in a body whose effective
  feature set lacks `fma` becomes:
  `ta = a; tb = b; tc = c; acc = tc;` then, for each lane i, `ea/eb/ec = Extract(N; t*, i)`,
  `r = std.core.float.fma_fXX(ea, eb, ec)` (a `Call` terminator to a MIR fn constant), `acc = Insert(N; acc, i, r)`;
  finally `dest = acc`. The oracle and native code therefore run the same single-rounding routine. The callee is an
  ordinary MIR fn constant, so the emission marker (`compiler/driver/pipeline.ax`) emits it, also in freestanding
  images (T514a lesson).
- The effective features are computed by `mb_fn_item_target_features` / `mb_session_target_features` /
  `mb_body_has_fma`. They copy the LIR builder's `lb_scan_target_features` rule exactly: the fn item found by
  `MirBody.fn_sym`/`sym`/`fn_name`, including impl members, `HirItem.target_features` plus a scan of its
  `@target_feature` attributes, and the validated `Thir.session_target_features`, joined by `x64_effective_features`.
  MIR and LIR therefore always agree on whether a body has `fma`. With `fma`, nothing changes: the MIR is still
  `VectorOp(Fma)`, so the VFMADD213 path of T473b runs.
- The callee is found by name **and** module path `std.core.float` (`mb_find_std_float_fma`), so a user fn named
  `fma_f64` is never taken. `std/core/float.ax`: `fma_f64` / `fma_f32` are now `pub` (bodies unchanged).
  `std/simd/mod.ax` gets `use std.core.float.fma_f64` / `fma_f32`, so the std loader loads `std.core.float` together
  with `std.simd` (tested by `freestanding_no_float_import.ax`, which imports nothing from `std.core.float`).
- `compiler/target/x64/frame.ax`: the non-FMA3 `X64_MI_VEC_FMA` encoding is removed for both element types: the
  f64 MULPD + ADDPD and the f32 double-rounding sequence (product in f64, add, CVTSD2SS). The machine-IR verifier
  (`x64_verify_checked`) now rejects any `X64_MI_VEC_FMA` without the FMA3 flag, or in a body without `fma`, with the
  new internal error `X64_VERIFY_ERR_FMA_NO_FMA3` (13). The encoder branch is a `ud2` that cannot be reached, as a
  second guard. The FMA3 paths (VEX.128 and VEX.256) are untouched.

## Tests (`tests/run/simd/fma_fallback/`)
- `gen_fma_fallback.py` is a static fixture generator and the independent oracle. It computes IEEE
  fusedMultiplyAdd with Python `fractions`: the exact a*b+c rounded once (round to nearest, ties to even), with
  overflow handling, the sign of exact zeros, NaN, inf*0 and inf-inf. NaN lanes print `nan`. `gen_check.test` runs
  `--check`.
- `baseline.ax` (no attribute) checks f64x4 `simd_fma`, f64x2 `.fma()`, f32x8 `simd_fma` and f32x4 `.fma()`.
  `avx2_nofma.ax` (`@target_feature("avx2")`) checks all four through `simd_fma`. Each prints 64 lanes as bit
  patterns plus `scalar ok`, the result of comparing every lane against the scalar std fma (`f64.mul_add` /
  `f32.mul_add`) on the same inputs. Corpus:
  - cancellation: (1+2^-30)(1-2^-30)-1 = -2^-60 (`bc30000000000000`), 3*0.1-0.3, 0.1*0.1-0.01;
  - overflow to +inf and -inf, an overflowing product whose fused result is finite, and c = -inf;
  - a product of 2^-1075 (f64) or 2^-150 (f32), half the smallest subnormal, plus an odd normal c, where the fused
    result rounds up (`0010000000000002` / `00800002`);
  - signed zeros: tiny negative exact result gives -0, -0*5 + -0 gives -0, and -0 + +0 gives +0;
  - NaN operand, inf*0, inf-inf, inf;
  - **f32 double rounding:** a = 0x37800001, b = 0x3F7FFFFE, c = 0x43800001 (and its negation). The exact
    result lies 2^-62 below the f32 midpoint 256+3*2^-16. A single rounding gives 0x43800001. The old T472
    fallback (exact product in f64, add, round to f32) rounds to the midpoint first and then to even, giving
    0x43800002. The case was constructed by hand and checked with the oracle. A random search of 200,000
    lanes (`--search 200000`) found no differing lane, as expected for such a rare event, so the constructed
    case is pinned instead.
- `freestanding_f64x2.ax` (`--profile freestanding`, `@entry _start`) is a baseline f64x2 `.fma()` with
  bit-exact lanes. It exits 42, links with no undefined symbol, and passes in interp, native and native-O1.
  `freestanding_no_float_import.ax` is the same check without any `std.core.float` import.
- `fma_forms.ax` + `check_fma_forms.py` + `check_fma_forms.test` disassemble a `--kind obj` build with GNU objdump:
  - `base_*` and `nofma_*` (avx2) bodies contain no MUL/ADD of any width, no VFMADD, and at least one `call` per
    lane;
  - `fma_*` (`avx2,fma`) bodies contain exactly one VFMADD213PD/PS (on YMM for 256-bit) and no call;
  - `fma_f64` and `fma_f32` are defined in the object.
- `tests/run/simd/avx2_native/avx2_fma.ax`: the avx2-without-fma body `nofma_f64x4` now also checks the inexact
  lanes (-2^-60, bit pattern) that it skipped before.
- `tests/lir/simd/vec_ops_baseline.test` (path added by the coordinator): the baseline `simd_fma` no longer lowers
  to `vfma.v128.f32x4`. The expectation is now `call fma_f32;`. The `.ax` was not in my paths, so the vfma form was
  not moved into an `@target_feature("fma")` fn there. The VFMA LIR and machine forms stay covered by the `fma_*`
  bodies of `tests/lir/simd_avx2/avx2_forms.ax` (objdump, all three builds) and by `check_fma_forms.py`.

## Results
Build `build-T472a` (`tools/build_axiomc.py`): BUILD-AXIOMC OK, O1 fixed point axiomc2 == axiomc3
(sha256 1cf75305b75e3240…), STAGE0-GUARD OK. `archcheck.py`: 270 files, 0 violations.

Final compiler `build-T472a/axiomc2.exe`, built by `tools/build_axiomc.py`: BUILD-AXIOMC OK, O1 fixed point
axiomc2 == axiomc3 (sha256 8ee35864ded7da36…), STAGE0-GUARD OK. `archcheck.py`: 270 files, 0 violations.
`gen_fma_fallback.py --check`: ok.
Note: the main-tree build also picked up another task's uncommitted `compiler/own/{cap,init}.ax`. The snapshot gate
(`build-snap-T472a`) rebuilds with only this task's change set.

All runs below use `axiomc2.exe`, `-j 2`, `--exclude-requires axiom0-internal`:
- Task tests `run/simd/fma_fallback`: 15 ids. The 4 run programs × interp/native/native-O1 = 12 PASS, plus
  `check_fma_forms.test` (objdump), `gen_check.test` and `missing_std_float.ax` (ui). WEAK-NATIVE 0.
- Affected set: TOTAL 943, PASS 938, FAIL 1, SKIP 4. The set is `run/simd/**` (incl. avx2_native, sse2_native,
  sse41_native, v256_split), `lir/simd`, `lir/simd_avx2`, `mir/simd_interp`, `opt/simd_const`, `std/simd`,
  `std/math`, `conformance/p12`, `typeck/simd`, `ui/simd`, `link/freestanding_reachability`, `run/diag_code_names`,
  `run/diag_ux2`, `mir/verify`, `ui/verify`. The one FAIL was `typeck/simd/simd_ops_pos.test`, fixed afterwards
  (re-run: `typeck/simd` 10 PASS, 4 SKIP). The 4 SKIPs predate this task: `typeck/simd/const_selector/*`, both
  native legs, carry `// native-after: T472`.
- Smoke (`--smoke`): TOTAL 59, PASS 59 (WEAK-NATIVE 3, pre-existing in the smoke pool).
- Selfhost groups `selfhost/mir`, `selfhost/isel`, `selfhost/verify`, `selfhost/diag` and the `bundles_current`
  tests: TOTAL 28, PASS 28.

## Round 0 additions (coordinator requests during the task)
- `tests/mir/simd_interp/gen_simd_interp.py` + `float_lanes_f32.ax` / `float_lanes_f64.ax` and
  `tests/typeck/simd/simd_ops_pos.ax` declare their own simd intrinsics and import no std module, so
  `std.core.float` is not loaded there. Each now has `use std.core.float.fma_f32/fma_f64` (the generator emits it;
  the two fixtures were regenerated through `gen_float_file`, and the diff is exactly the 4 added lines each).
- **Missing callee is a diagnostic, not a panic.** Before, the native build of such a program died with
  `panic: assertion failed`: the MI verifier rejected the fma and `pipeline.ax`/`session.ax` return false without a
  message, which predates T472a. Now, when the body lacks `fma` and `std.core.float` is not loaded, the MIR
  builder keeps `VectorOp(Fma)` and marks it (`MirRvalue.variant_idx = 0x464D4E53`, "FMNS", `MB_FMA_NO_STD_MARK`).
  The MIR verifier (`verify_mir_simd_fma_std`, called from `verify_mir`) reports the new
  **`AX_SIMD_FMA_NEEDS_STD_FLOAT` (325)**: "vector fma without the `fma` target feature needs std.core.float (use
  std.simd or std.core.float)". It fires under `check`, `build` and `run --interp`.
  - The code is registered in `compiler/diag/code.ax` (name and default message) and `spec/diagnostics.md` (SIMD
    rows). `compiler/diag/explain` is untouched (owned by T514i); `run/diag_code_names` and `run/diag_ux2` pass.
  - Loading `std.core.float` automatically was not possible from the MIR builder: modules are loaded by the
    driver before HIR exists.
  - The marker is used instead of recomputing features in the verifier because the verifier is re-run after
    optimisation passes with other or dummy fn items, and a feature-based check there would flag valid
    `fma`-body fmas.
  - Test: `tests/run/simd/fma_fallback/missing_std_float.ax` (ui). It expects the error at the baseline fma and no
    diagnostic on the `@target_feature("fma")` fma next to it.

## Notes / follow-ups
- `std/simd/mod.ax` is generated by `tests/std/simd/gen_simd.py`. The generator template now emits the same two `use std.core.float.fma_f64/fma_f32` lines (path added by the coordinator), and `python tests/std/simd/gen_simd.py --check` reports `OK ... is up to date (225735 bytes)`, so mod.ax is reproduced byte-identically.
- `pipeline.ax` / `session.ax` turn any x64 machine-IR verifier error into `panic: assertion failed` with no message
  (pre-existing; outside paths). A follow-up should print `x64_verify_error_msg(rc)` as an ICE.
- The MIR inliner (`compiler/opt/inline`) does not check target features (pre-existing). If it inlined an
  `@target_feature("fma")` body into a body without `fma` at -O1, the VFMA MI would now fail the MI verifier
  instead of being silently unfused. No current test triggers this (`avx2_fma.ax` and `fma_fallback/*` pass at
  -O1). The architect may want a feature-compatibility legality check in `inline_check_legality`.
- Performance of the baseline per-lane path is out of scope (ADR-0060 consequences).

## Files changed
- compiler/mir/builder.ax
- compiler/target/x64/frame.ax
- compiler/verify/verifier.ax
- compiler/diag/code.ax
- spec/diagnostics.md
- tests/mir/simd_interp/gen_simd_interp.py
- tests/mir/simd_interp/float_lanes_f32.ax
- tests/mir/simd_interp/float_lanes_f64.ax
- tests/typeck/simd/simd_ops_pos.ax
- tests/run/simd/fma_fallback/missing_std_float.ax
- std/core/float.ax
- std/simd/mod.ax
- tests/std/simd/gen_simd.py
- tests/run/simd/avx2_native/avx2_fma.ax
- tests/lir/simd/vec_ops_baseline.test
- tests/run/simd/fma_fallback/gen_fma_fallback.py
- tests/run/simd/fma_fallback/gen_check.test
- tests/run/simd/fma_fallback/baseline.ax
- tests/run/simd/fma_fallback/avx2_nofma.ax
- tests/run/simd/fma_fallback/freestanding_f64x2.ax
- tests/run/simd/fma_fallback/freestanding_no_float_import.ax
- tests/run/simd/fma_fallback/fma_forms.ax
- tests/run/simd/fma_fallback/check_fma_forms.py
- tests/run/simd/fma_fallback/check_fma_forms.test

STATUS: COMPLETE round=0
