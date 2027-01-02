---
id: T461d
title: E12.2 — `sin_f32` and the other math functions get a fast path (1450 ns a call today, C about 11 ns)
phase: P12-numeric-floating-point-simd
owner: axiom-stdlib
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T798a]
priority: 18
status: done
attempts: 1
paths: [std/math, tests/run/math_fast, tests/conformance/p12, tests/perf/math_fast]
spec: [spec/SPEC-41-floating-point.md, _workspaces/reports/ui-speed/README.md]
covers: [REQ-OWNER-014]
started: 2027-01-02 14:43:48
finished: 2027-01-02 19:07:06
---
# T461d — E12.2 — `sin_f32` and the other math functions get a fast path

## Goal
`sin_f32(x)` is `sin(x as f64) as f32`, and `sin` always takes the most exact way: Payne-Hanek reduction with 192 bits of 2/pi and a Taylor series in double-double. Measured per call at `-O1`/`-O2`: sin, cos, tan about 1500 ns, `exp_f32` 680 ns, `ln_f32` 590 ns; `sinf` of the C library about 11 ns.

## Scope
- `f32`: a polynomial or table in plain `f64` with a short reduction for usual sizes; the present code only for very large arguments and for the few cases near the middle of two `f32` values. The results stay the same bits as today.
- `f64`: a fast path with a proven error bound and a test that decides whether rounding is safe; otherwise the present code. The accuracy promised in SPEC-41 does not get worse, and the results stay the same bits as today.
- All functions of `std.math` that use the double-double kernels: sin, cos, tan, sincos, asin, acos, atan, atan2, exp, exp2, expm1, ln, log2, log10, ln_1p, powf, sinh, cosh, tanh, cbrt, hypot.
- Same bits on every target and in the interpreter: no FMA unless it is exact everywhere, no dependence on CPU features.

## Acceptance
- [ ] `f32` functions of one argument: compared with the present code for **all** 2^32 bit patterns for sin, cos, exp, ln (a tool outside the normal suite, its output in the report), and for a fixed sample of at least 10 million in the others.
- [ ] `f64`: at least 10 million arguments a function, among them hard cases, multiples of pi/2, the ends of the range, subnormals; 0 differences from the present code.
- [ ] Measured per call at `-O2` in the report: `f32` at most 40 ns, `f64` at most 80 ns for usual arguments. A perf test guards a loose limit.
- [ ] Task gate passes; report `_workspaces/reports/T461d-report.md` with exact `## Files changed`.

## Out of scope
- Functions with lower accuracy, SIMD versions. `docs/`, `bootstrap/axiom0/`.

## Log
- 2027-01-01 created from the measurement for the GUI direction (ADR-0071)
- 2027-01-02 14:43:48 started (attempt 1) T461d-impl
- 2027-01-02 19:07:06 accepted by QA -> done
