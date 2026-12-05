---
id: T464a
title: Fix — SIMD shuffle selector accepts a `const` array item and folded constant lane indices (AXS-SIMD-012)
phase: P12-numeric-floating-point-simd
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: sonnet
depends: [T464, T465]
priority: 155
status: done
attempts: 1
paths: [tests/typeck/simd/const_selector]
locks: [compiler/types/typeck.ax, compiler/types/check, compiler/mir/builder.ax]
spec: [spec/SPEC-42-simd.md]
covers: [REQ-SIMD-054]
started: 2026-12-05 13:51:42
finished: 2026-12-05 19:02:24
---
# T464a — shuffle selector as a compile-time constant array

## Goal
SPEC-42 AXS-SIMD-012 requires the `shuffle` lane selector to be a "compile-time constant array". Today
`tc_simd_const_int` (`compiler/types/typeck.ax:8309`, used at :8464 and :8494) accepts only integer literals written
inline: a selector given as a `const` array item, or lane indices such as `1 + 2` or a `const` integer, is rejected as
dynamic. T464-QA F1 also notes the restriction carries no `BOOTSTRAP-SHORTCUT(...)` tag.

## Scope
- Evaluate the selector with the existing constant evaluator used for `const` items (no new evaluator): accept an
  array literal whose elements are constant integer expressions, a path to a `const` array item, and `const` integer
  items as elements. Range checks (`sel < 2 * lanes`, `idx < lanes`) apply to the evaluated values.
- A genuinely dynamic selector keeps its current diagnostic.
- If any form cannot be supported without a comptime feature that does not exist yet, keep the restriction for that
  form only and tag the code site `BOOTSTRAP-SHORTCUT(<retiring task>)` naming an open task; state it in the report.

## Acceptance
- [ ] Run tests under `tests/typeck/simd/const_selector/` (interp + native-O0/O1 or `native-after: T472` exactly like
  the existing SIMD run tests): selector as `const SEL: [4]u32 = [3, 2, 1, 0]`, as `[1 + 2, K, 0, 1]` with `const K`,
  and an out-of-range constant (`AX_*` diagnostic, compile-fail ui test). Each run test checks exact `stdout:`.
- [ ] Existing `tests/typeck/simd`, `tests/mir/simd`, `tests/mir/simd_interp`, `tests/opt/simd_const` unchanged and PASS.
- [ ] Selfhost groups `types`, `typeck` PASS in the gate.

## Out of scope
- Native vector codegen (T472).

## Notes
- Source: `_workspaces/reports/T464-qa.md` Follow-ups F1.

## Log
- 2026-12-03 created by architect (T311 gate review; T464-QA F1)
- 2026-12-05 13:54 coordinator: widened `locks:` to include `compiler/mir/builder.ax` (`SIMD_SHAPE_SHUFFLE` lowering must read evaluated const selectors from THIR in addition to typeck validation).
- 2026-12-05 13:51:42 started (attempt 1) t464a-impl
- 2026-12-05 19:02:24 accepted by QA -> done
