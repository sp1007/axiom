---
id: T588
title: E14.6 — `match` / `if let` / `while let` on a view scrutinee binds the payload as views
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T558a, T558b]
priority: 11
status: todo
attempts: 0
paths: [compiler/types/check, compiler/types/exhaust.ax, compiler/mir/builder.ax, compiler/own/cap.ax, compiler/own/init.ax, tests/run/match_view, tests/ui/match_view]
spec: [spec/SPEC-11-capability.md, spec/SPEC-50-unsafe-ub-ffi.md, spec/decisions/ADR-0067-move-out-of-views.md]
covers: [REQ-CAP-012]
timeout_min: 300
---
# T588 — E14.6 — `match` / `if let` / `while let` on a view scrutinee binds the payload as views

## Goal
`match view(p.r) { Option.Some(q) => q.x, Option.None => 0 }` compiles and moves nothing (SPEC-11 AXS-CAP-012 rule 4). Today it gives
`AX_TYPE_MISMATCH`, so the only way to look at a payload behind a view is `match p.r`, which moves it and drops it twice. T589 rejects that
form and needs this one as the replacement, so this task comes first.

## Scope
- Scrutinee of type `view<E>` or `mut_view<E>` (an expression `view(place)`, a local or parameter `p`, a call that returns a view) in `match`,
  `if let`, `while let` and `let ... else`, with variant, struct, tuple and nested patterns, `|` patterns, `@` bindings and guards.
- Binding types: through `view<E>` a `Copy` payload is copied and any other payload `F` is `view<F>`; through `mut_view<E>` every payload is
  `mut_view<F>`. In a generic body a type parameter without a `Copy` bound counts as not `Copy`.
- MIR: the discriminant is read in place and the bindings are reborrows of payload places. No temporary owns the scrutinee.
- Capability: bindings keep the root of the scrutinee (AXS-CAP-010); bindings of one pattern are disjoint, so two `mut_view` bindings of one
  variant are allowed; a binding kept past the owner is `AX_CAP_OUTLIVES_OWNER`.
- Exhaustiveness is the same as for the value.

## Acceptance
- [ ] `tests/run/match_view` (interp, native, native-O1; exact stdout, drop order printed): a droppable payload read through `view` and changed through
  `mut_view`, nested `Option<Option<R>>`, a tuple, `if let`, `while let`, `let ... else`, a guard, a generic function with `T = R` and `T = i32`.
  Each `R` is dropped exactly once.
- [ ] `tests/ui/match_view`: non-exhaustive match, a binding that outlives the owner, write through a `view` binding, a `mut_view` binding together
  with another live view of the same payload, `let r: R = q` where `q` is a `view<R>` binding.
- [ ] MIR golden or dump in the report: no `move` of the scrutinee or payload.
- [ ] `FIXED-POINT (O1) OK`; `memgate` PASS.
- [ ] Full task gate passes, failing ids within `_workspaces/baseline-failures.txt`, `0 WEAK-NATIVE` for the new tests.
- [ ] Report `_workspaces/reports/T588-report.md` with exact `## Files changed`.

## Out of scope
- Rejecting `match p.r` (T589, T590). `bootstrap/axiom0/`, `docs/`.

## Notes
- axiom0 cannot compile the new form: do not use it in `compiler/` or in std modules that are part of the compiler bundle.
- T558b changes `compiler/types/check/patterns.ax` and `compiler/mir/builder.ax`; build on its version.

## Log
- 2026-12-22 created by architect (unblock-T558a, ADR-0067)
