---
id: T599u
title: E14.6 — `let r = 1` and then `print_int(r)` is refused; `let W { .. } = w` uses up `w`
phase: P14-comptime-2-0
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T599r]
priority: 158
status: done
attempts: 1
paths: [compiler/types, compiler/mir, compiler/own, tests/run/obvious_flow, tests/ui/obvious_flow]
spec: [spec/requirements/OWNER.md, spec/SPEC-11-capability.md]
covers: [REQ-OWNER-014]
started: 2027-01-01 18:10:20
finished: 2027-01-01 20:39:57
---
# T599u — E14.6 — `print_int` of a variable without a type; the empty pattern

## Goal
Two plain programs are refused (REQ-OWNER-014: the obvious way to write it is right):
1. `let r = 1` and then `print_int(r)` gives `AX_TYPE_MISMATCH: expression type differs from the expected type`. `print_int` takes every integer type; the type of `r` is still open at the call and counts as wrong.
2. `let W { .. } = w` takes nothing out of `w`, but a later use of `w` gives `AX_MOVE_USE_AFTER_MOVE`. `match w { W { .. } => ... }` is the same question.

## Scope
- An argument whose type is an integer that is not fixed yet is accepted; it gets its type later in the function or the default `i32`. The same for `print_int(q + 1)`, `-q`, a field, a loop counter, and for the other built-in functions that take any integer or float type.
- A pattern that binds nothing that moves leaves its source as it was.

## Acceptance
- [ ] Run tests (interp, `-O0`, `-O1`): `let r = 1` before `print_int(r)`; a later use fixes the type to `u8`, `i64`, `usize`; `let mut i = 0` counted up in a loop and printed; exact stdout. `print_int("x")` and `print_int(1.5)` are still refused, with a text that says what to write.
- [ ] `let W { .. } = w` then `w` used, moved, and dropped once; the same through a field, a closure capture and a view.
- [ ] Task gate passes; report `_workspaces/reports/T599u-report.md` with exact `## Files changed`.

## Out of scope
- `docs/`, `bootstrap/axiom0/`.

## Log
- 2027-01-02 created by the review of T599r
- 2027-01-01 18:10:20 started (attempt 1) T599u-impl
- 2027-01-01 20:39:57 accepted by QA -> done
