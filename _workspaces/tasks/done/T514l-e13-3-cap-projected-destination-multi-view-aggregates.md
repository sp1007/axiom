---
id: T514l
title: E13.3 fix — returned views written into a projected destination are never rooted; multi-view aggregates keep only the last capability
phase: P13-low-level-systems-unsafe-frees
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T514g, T514h]
priority: 162
status: done
attempts: 1
paths: [compiler/own, tests/ui/cap_proj_dest_aggregate, tests/run/cap_proj_dest_aggregate, tests/run/closure/qa_mixed_captures.ax, tools/affected_map.txt]
locks: []
spec: [spec/SPEC-11-capability.md, spec/decisions/ADR-0059-view-roots-generic-closure-owner-access.md, 0124]
covers: [REQ-CAP-145, REQ-CAP-026, REQ-CAP-019]
started: 2026-12-13 16:59:50
unblocks: 1
finished: 2026-12-13 17:51:01
---
# T514l — Projected call destinations and multi-view aggregates hold all their capabilities

## Goal
Close two pre-existing soundness gaps in the capability analysis found by the T514f QA gate
(`_workspaces/reports/T514f-qa.md` §Follow-ups 1–2), as decided in ADR-0059 amendment A3 and stated in SPEC-11
AXS-CAP-010 ("Projected destinations and multi-view aggregates"):
1. `h.v = first(view(y))` (non-generic rule 1) and `h.v = pick(view(x), view(y))` (generic) are accepted even when
   `y` dies while `h.v` is still used. Cause: `own_mark_returned_view_calls` (`compiler/own/init.ax`) and
   `cap_call_root_local_at` (`compiler/own/cap.ax`) skip calls whose `destination.proj_count != 0`.
2. `let t = (view(y), view(x)); keep = t` (or `keep = id(t)`) with `y` dying is accepted: an aggregate of several
   views holds only the last operand's capability, at width 1.

## Scope
- Projected destination: a call result (and any view-containing value) written into a projection is held by the
  destination's **base local** as a weak update (the local keeps its previous capabilities and gains the new ones).
  Apply this to returned-view call marking and to the capability slot dataflow (`cap_fast_*`), for rule 1, 2 and 3
  callees (ADR-0059 D1) alike.
- Aggregates: an `Aggregate` rvalue (tuple, struct, array, enum variant, closure environment) with several
  view-containing operands gives the destination the union of every operand's capabilities. A body containing such
  an aggregate counts toward the slot width exactly like a multi-root call; overflow widens per amendment A2 (never
  drop a root). Copy/move of the aggregate, passing it as an argument (generic or fn-value call roots) and
  projecting a view out of it carry all capabilities.
- Keep width 1 and the current cost for bodies with neither multi-root calls nor multi-view aggregates.
- Duplicate capabilities on the same place stay merged (exclusive wins), as in T514f.
- Update `tests/run/closure/qa_mixed_captures.ax` so it conforms to SPEC-11 AXS-CAP-010/011 (ADR-0059 A3 + D3):
  the closure `c` captures `(view(a), mut_view(b), view(s))`, so reading `b` directly between the two calls to `c`
  (`if b != 25`) is legitimately rejected with `AX_CAP_CONFLICT_READ`. Remove only that intermediate read of `b`
  (checking `b == 30` after `c`'s last call, while keeping `r1 == 65`, `r2 == 70`, and all mixed-capture semantics
  intact). Do **not** weaken the capability rule.

## Acceptance
- [ ] `tests/ui/cap_proj_dest_aggregate/` (compile-fail, `AX_CAP_OUTLIVES_OWNER` with the exact span): projected
  destination with a non-generic rule-1 callee; with a generic multi-root callee (`pick<T>`); with a fn-value call
  (rule 3); nested projection (`h.a.b = first(view(y))`); a tuple of two views with the first owner dying
  (`keep = t`), the same through `keep = id(t)`, a struct literal of two views, an array of two views, and
  a projected field write into an aggregate (`t.0 = view(y)`). Also `AX_CAP_CONFLICT_READ` for a `mut_view`
  result written into `h.m` followed by a read of the owner while `h.m` is used. Each test must fail on the
  current compiler (reported accepted): show the pre-fix results in the report.
- [ ] Accepted cases (run tests, `modes: interp native`, observable stdout + exit code): the same shapes with every
  owner alive; a weak update that keeps an older capability alive is accepted when the older owner also lives.
- [ ] A body with an aggregate of 9 distinct views (one owner dying) is rejected (overflow widens, A2).
- [ ] `tests/run/closure/qa_mixed_captures.ax` updated to check `b` only after `c`'s last call (preserving all
  mixed-capture assertions: `r1 == 65`, `r2 == 70`, `b == 30`) and passes in `interp`, `native`, `native-O1`.
- [ ] No regression: `tests/ui/cap`, `tests/ui/cap_return_view`, `tests/ui/cap_return_view_generic`,
  `tests/run/cap*`, `tests/ui/closure`, `tests/run/closure`, `tests/ui/own`, `tests/run/own`, `tests/verify/own`,
  `tests/conformance/adversarial`, `tests/selfhost/own`, `tests/selfhost/cap` and the per-task gate suite pass in
  `build-snap-T514l`; the compiler still builds itself (stage 2) with the new analysis; `archcheck.py` is clean.
- [ ] Any `compiler/` or `std/` source the new rule rejects is listed as a blocker with file:line (do not weaken
  the rule to admit it); the architect files fix tasks.
- [ ] `tools/affected_map.txt`: the `compiler/own` row also selects the two new groups; `python
  tools/axtest_affected.py --check-map` passes.
- [ ] Report `_workspaces/reports/T514l-report.md` with exact `## Files changed`.

## Out of scope
- Per-field capability tracking (ADR-0059 A3 option (b)); the weak update on the base local is deliberately
  conservative.
- Method values (`Type.method` as a fn value): not supported by the front end; see ADR-0059 "Method values".

## Notes
- Depends on T514g (closure roots) and T514h (owner access), which also edit `compiler/own`; build on their slot
  model rather than in parallel.
- T514f lessons: the capability copy is shallow (`mir_copy_place` shares `projs`); dedup by place, not by pointer.
- `bootstrap/axiom0` is frozen (ROADMAP R3). Canonical syntax: `=` only, `.` paths.

## Log
- 2026-12-10 created by architect (T514f QA follow-ups 1 and 2, merged: both live in the returned-view marking and
  the capability slot dataflow of `compiler/own`; ADR-0059 A3)
- 2026-12-13 14:03:49 started (attempt 1) T514l-impl
- 2026-12-13 15:38:31 block: QA round 0 F1: tests/run/closure/qa_mixed_captures.ax violates AXS-CAP-010/011 (reads b while closure mut_view(b) is live) and is outside T514l paths:; needs architect to grant path or update test
- 2026-12-13 15:39:20 unblocked (cycle 1) 
- 2026-12-13 16:59:50 started (attempt 1) T514l-impl
- 2026-12-13 17:51:01 accepted by QA -> done
