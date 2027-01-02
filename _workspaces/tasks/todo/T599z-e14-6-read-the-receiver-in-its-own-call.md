---
id: T599z
title: E14.6 — `v.push(v.len())`: the receiver can be read in the arguments of its own call
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T558p]
priority: 19
status: todo
attempts: 0
paths: [compiler/own, compiler/mir/builder.ax, compiler/verify, tests/run/two_phase_read, tests/ui/two_phase_read]
locks: [spec/SPEC-11-capability.md]
spec: [spec/SPEC-11-capability.md, spec/decisions/ADR-0061-two-phase-call-arg-mut-view.md]
covers: [REQ-OWNER-014]
---
# T599z — E14.6 — `v.push(v.len())`: the receiver can be read in the arguments of its own call

## Goal
`v.push(v.len())` is refused with `AX_CAP_CONFLICT_READ`. It is the obvious way to write it, for every type with methods, not only `Vec`. Reproduced on `main` `4b17833b`:

| Program (`s: S`, `add(self: mut_view<Self>, k: i32)`, `get(self: view<Self>) -> i32`) | Today |
|---|---|
| `s.add(s.n)`, `add2(mut_view(s), s.n)` | accepted (ADR-0061) |
| `s.add(s.get())`, `v.push((v.len() as i32) + 1)` | `AX_CAP_CONFLICT_READ` |
| `vec_push(mut_view(v), vec_len(view(v)))` | `AX_CAP_CONFLICT_READ` |

## Scope
- SPEC-11, two-phase activation (ADR-0061): while the temporary `mut_view` of a call is only reserved, a later argument of the same call may also create a read `view` of the owner, if that view and everything that carries it ends before the call runs. Explicit `view(...)` and the implicit one of a method receiver are the same.
- Still refused: a view that lives into the call (`v.push2(v.first_view())`, `f(mut_view(a), view(a))`), a write or a move of the owner in an argument, a named `let m = mut_view(a)`.
- The same for the index place of an assignment: `a[g(view(a))] = x`.

## Acceptance
- [ ] `tests/run/two_phase_read` (interp, native, native-O1, exact stdout): every row, nested calls (`v.push(v.len() + v.len())`, `s.add(t.add2(s.get()))`), a droppable argument, a panic in the argument with drop counts, in a loop and in a closure.
- [ ] `tests/ui/two_phase_read`: every "still refused" line, with a view hidden in a struct, an `Option`, a closure and a generic return value.
- [ ] No old `tests/ui` expectation changes, except one that is exactly a row above; name it in the report.
- [ ] `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`; all of `run/`, `ui/`, `conformance/`, `selfhost/own_mir_verify`; report `_workspaces/reports/T599z-report.md` with exact `## Files changed`.

## Log
- 2027-01-02 created by the reviewer from the request of the owner for `Vec` methods
