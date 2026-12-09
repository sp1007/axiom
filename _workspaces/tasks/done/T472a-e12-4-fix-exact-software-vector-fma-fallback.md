---
id: T472a
title: E12.4 fix — vector `simd_fma` without `fma` is not fused natively (MULPD + ADDPD); exact software fallback via std.core.float
phase: P12-numeric-floating-point-simd
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: sonnet
depends: [T473b, T476]
priority: 161
status: done
attempts: 1
paths: [tests/run/simd/fma_fallback, tests/std/simd/gen_simd.py, tests/typeck/simd/simd_ops_pos.ax, compiler/verify/verifier.ax, compiler/diag/code.ax, spec/diagnostics.md, tests/mir/simd_interp/gen_simd_interp.py, tests/mir/simd_interp/float_lanes_f64.ax, tests/mir/simd_interp/float_lanes_f32.ax, tests/lir/simd/vec_ops_baseline.test, compiler/mir/builder.ax, compiler/mir/lower, compiler/target/x64/frame.ax, std/core/float.ax, std/simd/mod.ax, tests/run/simd/avx2_native/avx2_fma.ax]
locks: []
spec: [spec/SPEC-41-floating-point.md, spec/SPEC-43-simd-backend.md, spec/decisions/ADR-0060-simd-fma-software-fallback-and-overaligned-frames.md, tasks/0341, tasks/0344]
covers: [REQ-SIMD-110, REQ-SIMD-188]
started: 2026-12-09 17:00:39
finished: 2026-12-10 01:48:15
---
# T472a — Exact vector `fma` without the `fma` target feature

## Goal
`simd_fma` / `.fma()` on `f64x2`, `f64x4`, `f32x4` and `f32x8`, in a function compiled without the `fma`
feature, produces natively the single-rounded result `round(a*b + c)` that `--interp` produces. Today the
non-FMA3 branch of `X64_MI_VEC_FMA` in `compiler/target/x64/frame.ax` (from T472) emits MULPD + ADDPD for
f64. For a = 1+2^-30, b = 1-2^-30, c = -1, native prints "unfused" (0) while the oracle gives -2^-60. This
violates SPEC-41 AXS-FLT-014 rule 3. Follow-up 2 of the T473b QA gate; the mechanism is fixed by ADR-0060 D1.

## Scope
- ADR-0060 D1. When the function's effective features (`@target_feature` plus `--target-feature`, as T476
  computes them) lack `fma`, lower the float `simd_fma` at MIR level to per-lane calls of `std.core.float`
  `fma_f64` / `fma_f32`, then rebuild the vector. Make those routines reachable (`pub` or an internal
  re-export, plus the `use` the std loader needs) without changing their results.
- Remove the non-FMA3 `X64_MI_VEC_FMA` fallback in `frame.ax`, for f64 and f32. Reaching VFMA without `fma`
  becomes an internal error, which guards against a silent unfused fallback.
- With `fma` enabled the VFMADD213 path of T473b is unchanged (byte-identical code for `avx2_fma.ax`'s fma
  bodies).
- If the MIR builder cannot see the effective feature set within this task, use the ADR-0060 D1 fallback
  (inline exact machine code). In that case it must match the std routine bit-for-bit on the whole acceptance
  corpus, and the report must say so.

## Acceptance
- [ ] `tests/run/simd/fma_fallback/*.ax` pass under `--interp`, native and native `-O1`, with checked outputs
  (`WEAK-NATIVE 0`), in a baseline function (no `fma`) and in an `avx2`-without-`fma` function:
  - f64x2 and f64x4 lanes with a = 1+2^-30, b = 1-2^-30, c = -1 print -2^-60 (bit pattern printed);
  - cancellation, overflow to ±inf, a product that is subnormal while the result is normal, NaN/inf/signed-zero
    lanes;
  - at least one f32x4/f32x8 lane where the old double rounding (exact product in f64, then round to f32)
    differs from the single rounding (search a case with the oracle, then pin it), or the report shows that
    no such case exists among 10^6 random lanes compared against the oracle;
  - an equality check of every lane against scalar `f64.fma` / `f32.fma` on the same inputs.
- [ ] `tests/run/simd/avx2_native/avx2_fma.ax`: its avx2-without-`fma` body now also checks a lane that is not
  exact (the case it avoided before) and passes natively.
- [ ] A `--profile freestanding` build (`@entry _start`, as in `tests/link/freestanding_reachability`) of a program that uses baseline `f64x2.fma` links. It has no undefined symbol,
  so the std routine is emitted (T514a lesson).
- [ ] An MI/objdump-level check shows no MULPD+ADDPD sequence for the baseline fma and unchanged VFMADD213PD
  for the `fma` body.
- [ ] The per-task gate suite passes in `build-snap-T472a` under `axiomc2.exe`, including the selfhost `mir`
  and `isel` groups and `tests/selfhost/bundles_current.test`; `archcheck.py` is clean.
- [ ] Report `_workspaces/reports/T472a-report.md` with exact `## Files changed` and the mechanism chosen.

## Out of scope
- Performance of the baseline fma (performance work comes after the core tasks).
- Implicit contraction of `a * b + c` (must stay mul + add; AXS-FLT-014).
- Scalar `f64.fma` / `f32.fma` (already exact through `std.core.float`).

## Notes
- `compiler/mir/builder.ax` is a hot shared file, and T499j/T499k split it into `compiler/mir/lower` (both are
  in `locks:`). Keep the change minimal.
- Do not insert the call at LIR level: the MIR emission marker in `compiler/driver/pipeline.ax` would not see
  the callee (ADR-0060 D1 option b).
- `bootstrap/axiom0` is frozen (ROADMAP R3). Canonical syntax: `=` only, `.` paths.

## Log
- 2026-12-09 created by architect (T473b QA follow-up 2, ADR-0060 D1)
- 2026-12-09 17:00:39 started (attempt 1) 
- 2026-12-10 01:48:15 accepted by QA -> done
