---
id: T472c
title: E12.5 fix — the inliner never inlines a callee whose effective target features are not a subset of the caller's (AXS-CPU-013)
phase: P12-numeric-floating-point-simd
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T472a]
priority: 166
status: done
attempts: 1
paths: [compiler/opt/inline, compiler/mir/builder.ax, tests/opt/inline_target_features, tests/run/simd/inline_target_features]
locks: []
spec: [spec/SPEC-44-cpu-features-multiversioning.md, spec/SPEC-73-inlining-specialization-devirt.md, spec/decisions/ADR-0060-simd-fma-software-fallback-and-overaligned-frames.md, tasks/0403, tasks/0344]
covers: [REQ-SIMD-051, REQ-SIMD-011, REQ-SIMD-218]
started: 2026-12-14 02:15:21
finished: 2026-12-14 05:50:29
---
# T472c — Target-feature legality in `inline_check_legality`

## Goal
SPEC-44 AXS-CPU-013 requires that the inliner never inline a callee `g` into a caller `f` when
`effective_features(g) & ~effective_features(f) != 0` (`INLINE_ILLEGAL: TargetFeatureSubsetViolation`), even
when the call is inside `unsafe` or under an `is_x86_feature_detected` guard. `compiler/opt/inline`
(`inline_check_legality`) does not check target features at all (T472a report §Notes 2, QA §Follow-ups 1). Since
T472a the machine-IR verifier rejects a VFMA in a body without `fma` (`X64_VERIFY_ERR_FMA_NO_FMA3`), so inlining an
`@target_feature("fma")` / `"avx2"` body into a baseline body at -O1 would now hit that guard (an ICE), and before
T472a it would have leaked VEX/YMM code into an unguarded function.

## Scope
- Add an `INLINE_REASON_TARGET_FEATURE_SUBSET` block reason and the check in `inline_check_legality`, before the
  cost model, so `@inline(always)` and PGO never override it (AXS-INL-020/021).
- Compute effective features with exactly the rule the MIR builder and LIR builder use (fn item found by
  `MirBody.fn_sym`/`sym`/`fn_name` including impl members, `HirItem.target_features` plus `@target_feature`
  attributes, joined with the validated session features by `x64_effective_features`): reuse
  `mb_fn_item_target_features` / `mb_session_target_features` (export them from `compiler/mir/builder.ax` if
  needed) instead of a third copy. If the inliner cannot reach HIR, carry the effective feature mask on the
  call-graph node when it is built.
- Inlining a narrower callee into a wider caller (baseline into `fma`) stays legal.
- The block reason appears in the optimisation inspection trace if one exists (AXS-INL-035).

## Acceptance
- [ ] `tests/opt/inline_target_features/`: at -O1, a tiny `@target_feature("fma")` function (and one with
  `"avx2"`) called through `unsafe` from a baseline function, including with `@inline(always)`, is **not**
  inlined (the caller still contains the call — checked through the MIR/opt dump or the inspection trace);
  a baseline callee called from an `fma` function **is** inlined; a callee and caller with identical feature sets
  is inlined. At least the first case fails on the current compiler or would crash with the verifier ICE: show it.
- [ ] `tests/run/simd/inline_target_features/`: run tests (`modes: interp native native-O1`) of the same shapes
  with observable stdout and exit code; the fma result is bit-exact against the oracle (reuse the
  -2^-60 cancellation case of `tests/run/simd/fma_fallback`). `objdump -d` of the native-O1 baseline caller shows
  no VFMADD and no YMM register.
- [ ] No regression: `tests/opt`, `tests/opt2`, `tests/run/opt_*`, `tests/run/simd`, `tests/mir`,
  `tests/selfhost/opt`, `tests/selfhost/mir` and the per-task gate suite pass in `build-snap-T472c`; `archcheck.py`
  is clean (the opt layer may depend on the MIR layer, not the other way round).
- [ ] Report `_workspaces/reports/T472c-report.md` with exact `## Files changed`.

## Out of scope
- Multiversioning clone dispatch (T478).
- Target-feature checks in other interprocedural passes (specialization, LTO): note any you find in the report.

## Notes
- `compiler/mir/builder.ax` is also edited by T514c and T478 (`compiler/mir`); the scheduler serialises them. Keep
  the builder change to `pub` exports.
- `bootstrap/axiom0` is frozen (ROADMAP R3). Canonical syntax: `=` only, `.` paths.

## Log
- 2026-12-10 created by architect (T472a report §Notes 2, QA §Follow-ups 1; SPEC-44 AXS-CPU-013 was planned for
  T476 but not implemented there)
- 2026-12-14 02:15:21 started (attempt 1) T472c-impl
- 2026-12-14 05:50:29 accepted by QA -> done
