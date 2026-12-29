---
id: T588a
title: E14.6 — Safe code cannot write through a `view`, an immutable binding, or a matched place in a guard
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T588]
priority: 11
status: done
attempts: 1
paths: [compiler/own, compiler/types/check, compiler/mir/lower, std, tests/run/read_only_writes, tests/ui/read_only_writes, tests/ui/match_view, tests/mir/derive_bodies]
spec: [spec/SPEC-11-capability.md, spec/SPEC-03-core-semantics.md, spec/diagnostics.md, spec/decisions/ADR-0067-move-out-of-views.md]
covers: [REQ-CAP-024, REQ-OWNER-014]
started: 2026-12-29 14:52:13
finished: 2026-12-29 16:20:41
---
# T588a — E14.6 — Safe code cannot write through a `view`, an immutable binding, or a matched place in a guard

## Goal
Memory safety. Three programs that HEAD `df6737fc` accepts without a diagnostic (T588 gate, F4 and follow-ups):
| Program | Today |
|---|---|
| `match *p { E.A(q) if clr(mut_view(*p)) => q.x, _ => 0 }`, `clr` stores `E.B(99)`; the same with an owned scrutinee | returns 99: `q` reads the payload of another variant |
| `fn f(p: view<K>) { p.r.set(7) }` with `fn set(self: mut_view<Self>, x: i32)` | writes through the `view` |
| `let r = R { x: 1 }; let c = || r.set(7); c()` | writes to an immutable binding |

## Scope
- A binding of a pattern is live from the start of its guard to its last use in the arm. A write to, or a `mut_view` of, an overlapping part of the matched place in the guard is `AX_CAP_CONFLICT_MUT` (SPEC-11 AXS-CAP-011, AXS-CAP-012 rule 4), for places behind views and for owned scrutinees. A guard that writes the matched place while no binding of the arm is used stays as T588 left it; later arms read the place as it is then.
- The automatic `mut_view` of a method receiver obeys the same rule as a written `mut_view(place)`: every traversed view level is `mut_view`, and the root is a `mut` binding. Else `AX_TYPE_ASSIGN_IMMUTABLE` at the receiver; the help shows `mut_view<K>` for the parameter or `let mut r`. The body of a closure follows the same rule for captured variables.
- Search for siblings: index receivers, tuple fields, a view stored in a struct, operators and generic calls that take `mut_view<Self>`, fields of an immutable binding.
- std: fix every body the check reports. If a compiler file outside `paths:` breaks the rule, ask the orchestrator to extend `paths:`; do not weaken the check.

## Acceptance
- [ ] `tests/ui/read_only_writes`: the three programs and each sibling, exact code and place; the written replacement compiles.
- [ ] `tests/run/read_only_writes` (interp, native, native-O1; exact stdout with drops): the valid counterparts, among them a guard that only reads, a guard that writes another place, and `p.r.set(7)` through a `mut_view`.
- [ ] Mutation proof in the QA report: with the check disabled the new ui tests fail.
- [ ] `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`; memgate PASS; the task gate passes with failing ids within `_workspaces/baseline-failures.txt` and `0 WEAK-NATIVE` for the new tests.
- [ ] Report `_workspaces/reports/T588a-report.md` with exact `## Files changed`.

## Out of scope
- Moves out of views (T589), re-initialisation (T590), `docs/`, `bootstrap/axiom0/` (the compiler sources must still compile with it).

## Log
- 2026-12-28 created by architect (unblock-T559)
- 2026-12-29 14:52:13 started (attempt 1) T588a-impl
- 2026-12-29 architect: QA FAIL on derive_bodies MIR golden change; paths extended so impl can confirm the new MIR is intended and refresh the golden, or avoid the change.
- 2026-12-29 16:20:41 accepted by QA -> done
