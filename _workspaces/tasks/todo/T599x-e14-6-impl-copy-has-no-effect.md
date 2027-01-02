---
id: T599x
title: E14.6 — `impl Copy for S {}` is accepted and has no effect
phase: P14-comptime-2-0
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: []
priority: 161
status: todo
attempts: 0
paths: [compiler/types, compiler/own, compiler/mir, tests/ui/derive, tests/run/derive]
spec: [spec/SPEC-10-ownership.md]
covers: [REQ-OWNER-014]
---
# T599x — E14.6 — `impl Copy for S {}` is accepted and has no effect

## Goal
```
struct C { r: i64 }
impl Copy for C {}
fn main() { let a = C { r: 1 }; let b = a; print_int(a.r + b.r) }   // AX_MOVE_USE_AFTER_MOVE
```
The `impl` passes without a word and the type still moves; with `@derive(Copy)` the program runs. SPEC-32 itself writes `impl Copy for BarrierWaitResult {}`, and `tests/ui/derive/qa2_copy_struct_members_err.ax` counts a manual `impl` for the members of a derived type.

## Scope
- An empty `impl Copy for S {}` means the same as `@derive(Copy)`, with the same checks (each member is `Copy`, no `Drop`), also for enums and for `impl<T: Copy> Copy for G<T> {}`.
- One rule for the type checker, the move check, drops and the interpreter.

## Acceptance
- [ ] Run tests (interp, `-O0`, `-O1`): the program above, an enum, a generic type with a `Copy` and a non-`Copy` argument, a closure that captures the value.
- [ ] `ui` tests: a member that is not `Copy`, and a type with `Drop`, are refused at the `impl` with a text that names the member.
- [ ] Task gate passes; report `_workspaces/reports/T599x-report.md` with exact `## Files changed`.

## Out of scope
- `docs/`, `bootstrap/axiom0/`.

## Log
- 2027-01-02 created by the review of T798a, T798b and T599b
