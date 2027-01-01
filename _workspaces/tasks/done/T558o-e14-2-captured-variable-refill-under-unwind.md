---
id: T558o
title: E14.2 — `w = step(w)` on a captured variable with `--panic unwind`: a hidden drop flag instead of a refusal
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T558i, T558n, T558r]
priority: 15
status: done
attempts: 1
paths: [compiler/mir/builder.ax, compiler/mir/drop.ax, compiler/mir/async_lower.ax, compiler/own, compiler/traits/solver.ax, compiler/types/check/exprs.ax, tests/run/closure_refill, tests/ui/closure_capture, tests/run/closure_capture, compiler/mir/lower/control.ax, compiler/mir/gen_lower.ax, compiler/mir/lower/mono.ax, compiler/traits/mono.ax, tests/windows-only.list]
spec: [spec/SPEC-10-ownership.md, spec/SPEC-12-drop.md, spec/SPEC-54-panic-unwinding.md]
covers: [REQ-OWNER-014]
started: 2026-12-31 14:41:38
finished: 2026-12-31 21:53:04
---
# T558o — E14.2 — `w = step(w)` on a captured variable with `--panic unwind`: a hidden drop flag instead of a refusal

## Goal
```
let mut w = R { x: 1 }
let mut c = || -> i32 { w = step(w); w.x }
c(); c()
```
is correct in both panic modes. `step` takes `w` and returns the new value; the captured variable is empty only while `step` runs. With `--panic abort` T558r accepts it (T558i accepts `let old = w; w = step(old);`). With `--panic unwind` it is refused, because a panic in `step` would leave the closure
with a moved value that the owner drops again.

## Scope
- The captured place gets a hidden drop flag for the time between the move and the refill (as a local variable has today). If the call unwinds, the owner does not drop the value a second time, and a later call of the closure after `catch_unwind` cannot see
  it: decide between "the closure counts as used up and calling it panics with a clear message" and what SPEC-54 already says for a captured value after a caught panic; put the choice in the report.
- Members (`h.v = step(h.v)`), several captures, closures in closures, generators and `async` bodies, a closure stored in a struct or passed as `FnMut`.
- `fn twice<F: FnMut<i32>>(f: F)` called with this closure: the bound is accepted from the final capture mode, not from the first guess of the type checker (T558i-qa round 1, finding C). T558r does this for `--panic abort`; check first what is left.
- No flag and no cost where no panic can happen between the move and the refill, and none with `--panic abort`.

## Acceptance
- [ ] `tests/run/closure_refill`: exact drop counts for no panic, a panic at the first and at the second call, caught and not caught, for each form of the Scope (interp, native, native-O1; `--panic unwind` and `abort`).
- [ ] The refusal of T558i for this form and its test are replaced; a body that moves without a refill on some path is still refused.
- [ ] `FIXED-POINT (O1) OK`; memgate PASS; the task gate passes; report `_workspaces/reports/T558o-report.md` with exact `## Files changed`.

## Out of scope
- Moves out of a `mut_view` parameter (T590). `docs/`, `bootstrap/axiom0/`.

## Log
- 2026-12-25 created by architect (arch-findings-1225; T558i round 1). Not a safety hole: the compiler refuses today, hence after the Linux tasks
- 2026-12-26 architect (unblock-T558i, ADR-0070): depends += T558r, which accepts the form under `--panic abort`
- 2026-12-31 14:41:38 started (attempt 1) T558o-impl

- 2026-12-31 architect: paths extended control/gen_lower/mono per BLOCKED round 0 design.

- 2027-01-01 architect: paths extended tests/windows-only.list.
- 2026-12-31 21:53:04 accepted by QA -> done
