---
id: T588
title: E14.6 — `match` / `if let` / `while let` through a view reads the payload in place, without `view(...)`
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T558a, T558b]
priority: 11
status: done
attempts: 1
paths: [compiler/types/check, compiler/types/exhaust.ax, compiler/mir/builder.ax, compiler/mir/lower, compiler/own/cap.ax, compiler/own/init.ax, compiler/own/move.ax, compiler/mir/drop.ax, tests/run/match_view, tests/ui/match_view, tests/run/own_mut_view_fields/match_field_reinit_drop.ax, tests/run/own_mut_view_fields/qa_adv_drop_paths.ax, tests/mir/derive_bodies/enum_eq.mir, tests/perf/memory/stage1_stubs.txt, tests/run/opt_bce/opt_bce_probe.ax.in]
spec: [spec/SPEC-11-capability.md, spec/SPEC-12-drop.md, spec/SPEC-50-unsafe-ub-ffi.md, spec/decisions/ADR-0067-move-out-of-views.md]
covers: [REQ-CAP-012, REQ-OWNER-013]
timeout_min: 300
started: 2026-12-28 10:03:26
finished: 2026-12-28 23:37:23
---
# T588 — E14.6 — `match` / `if let` / `while let` through a view reads the payload in place, without `view(...)`

## Goal
The programmer writes `match p.r { Option.Some(q) => q.x, Option.None => 0 }` and it is correct: `q` names the payload in place and nothing is moved
(SPEC-11 AXS-CAP-012 rule 4, REQ-OWNER-013: the owner does not want programmers to have to remember `match view(p.r)`). Today that form moves the payload and drops
it twice. The explicit form `match view(p.r)`, which gives `AX_TYPE_MISMATCH` today, works too (rule 5). T589 then rejects only real moves, so this task comes first.

## Scope
- **Place scrutinee behind a view (rule 4).** Path with a `Deref` of a `view` or `mut_view`: `p.r`, `*p`, `self.r`, a view stored in a struct or tuple. The binding keeps type
  `F`; whether it is in place is decided after type checking, from the uses in the guard and the arm (for `let ... else`, the rest of the block). Suggested lowering: a hidden
  `view` of the payload, with every use of `q` rewritten to its `Deref`, so that the existing capability rules apply unchanged.
  - Through a `view`: always in place. A by-value use then is a move through a `Deref` of a `view`, which T589 rejects; until T589 it behaves as today.
  - Through `mut_view`s only: in place without a by-value use, otherwise moved when the pattern matches, as today (T445, T590).
  - An in-place binding is not dropped at the end of the arm. Writing the place while the binding is live is `AX_CAP_CONFLICT_MUT` with the help "move it out first: `let r = q`".
- **View scrutinee (rule 5).** Scrutinee of type `view<E>` or `mut_view<E>` (an expression `view(place)`, a local or parameter `p`, a call that returns a view) in `match`,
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
- [ ] `tests/run/match_view` runs the same cases written as `match p.r` / `match self.r` with no `view(...)`, through `view` and `mut_view`: field read, method call with
  `view<Self>`, comparison, a nested `match q`, `q` captured by a closure that only reads it, `T = R` and `T = i32`. Each `R` is dropped exactly once.
- [ ] Moves through `mut_view` still work: `match self.g { Option.Some(g) => { self.g = Option.None; eat(g) }, ... }` drops once; `tests/run/own_mut_view_fields` passes.
- [ ] `tests/ui/match_view`: an in-place binding read after its `mut_view` place was overwritten.
- [ ] `tests/ui/match_view`: non-exhaustive match, a binding that outlives the owner, write through a `view` binding, a `mut_view` binding together
  with another live view of the same payload, `let r: R = q` where `q` is a `view<R>` binding.
- [ ] MIR golden or dump in the report: no `move` of the scrutinee or payload.
- [ ] `FIXED-POINT (O1) OK`; `memgate` PASS.
- [ ] Full task gate passes, failing ids within `_workspaces/baseline-failures.txt`, `0 WEAK-NATIVE` for the new tests.
- [ ] Report `_workspaces/reports/T588-report.md` with exact `## Files changed`.

## Out of scope
- Rejecting by-value uses of a binding (T589, T590). `bootstrap/axiom0/`, `docs/`.

## Notes
- axiom0 cannot compile `match view(...)`, and in `match p.r` it still moves: do not use the first, or rely on the second for a droppable payload, in `compiler/` or in std modules that are part of the compiler bundle.
- T558b changes `compiler/types/check/patterns.ax` and `compiler/mir/builder.ax`; build on its version.

## Log
- 2026-12-22 created by architect (unblock-T558a, ADR-0067)
- 2026-12-23 orchestrator: owner feedback on `match view(p.r)`; ADR-0067 D3 amended, scope gets the in-place bindings of rule 4 (REQ-OWNER-013)
- 2026-12-28 08:50:27 started (attempt 1) T588-impl
- 2026-12-28 10:03:25 requeue: session cut (quota); continue from files on disk (not charged: attempt refunded)
- 2026-12-28 10:03:26 started (attempt 1) 
- 2026-12-28 orchestrator: paths += two own_mut_view_fields tests and the enum_eq MIR golden. AXS-CAP-012 rule 4 (an in-place binding is not dropped at the end of the arm) wins over the acceptance line "own_mut_view_fields passes" with the old drop order; the gate must derive the new order from the rule. paths += stage1_stubs.txt: the list is stale at HEAD (stub #00457, complete stage 1 = 4941 MB at df6737fc)
- 2026-12-28 orchestrator: paths += tests/run/opt_bce/opt_bce_probe.ax.in; probe patch from fix 1 applied (`match *sv` is read in place, case 16 may hoist).
- 2026-12-28 23:37:23 accepted by QA -> done
