---
id: T599y
title: E14.2 — `f(f(x))` with a parameter `F: Fn` is a move error
phase: P14-comptime-2-0
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T558p]
priority: 159
status: todo
attempts: 0
paths: [compiler/mir, compiler/own, tests/run/closure_forms, tests/ui/closure_forms]
spec: [spec/SPEC-10-ownership.md]
covers: [REQ-OWNER-014]
---
# T599y — E14.2 — `f(f(x))` with a parameter `F: Fn` is a move error

## Goal
```
fn app<F: Fn<i64, i64>>(f: F, x: i64) -> i64 { f(f(x)) }   // AX_MOVE_USE_AFTER_MOVE
```
`let y = f(x); f(y)`, `f(x) + f(x + 1)` and the nested call of a local closure all work. The MIR builder copies the callee into a temporary before it builds the arguments (`_3 = copy _1; _4 = copy _1(copy _2); _0 = move _3(move _4)`), because the argument mentions `f`; for a generic `F` the
move check counts that copy as a move. It is older than T558p.

## Scope
- The callee of a call is copied first only when an argument can change it (`f = g` inside an argument). A call of a `Fn` or `FnMut` parameter does not move it.
- The same for a callable in a field (`(s.f)((s.f)(x))`) and for method calls in the arguments.
- Evaluation order stays: an argument that assigns to a callee variable does not change which function is called.

## Acceptance
- [ ] Run tests (interp, `-O0`, `-O1`, `-O2`): the program above, three levels, `Fn` and `FnMut` with captured state, a field, two parameters `f(g(f(x)))`, a captured value with `Drop` (dropped once), a function pointer variable that an argument reassigns.
- [ ] `ui`: `f(f(x))` with `F: FnOnce` is still an error, at the second use.
- [ ] `FIXED-POINT (O1) OK`; task gate passes, with all of `ui/closure*`, `run/closure*`, `run/thread_capture_escape`, `ui/move_out_view`; report `_workspaces/reports/T599y-report.md` with exact `## Files changed`.

## Out of scope
- `docs/`, `bootstrap/axiom0/`.

## Log
- 2027-01-02 created by the review of T558p
