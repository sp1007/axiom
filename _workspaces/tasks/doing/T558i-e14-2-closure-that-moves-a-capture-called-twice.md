---
id: T558i
title: E14.2 — A closure that moves a captured value can be called more than once (repeated drop in safe code)
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T558a]
priority: 10
status: doing
attempts: 1
paths: [compiler/types/check/exprs.ax, compiler/types/types.ax, compiler/own, compiler/mir/async_lower.ax, compiler/lir/builder.ax, compiler/traits/solver.ax, tests/ui/closure_capture, tests/run/closure_capture]
spec: [spec/SPEC-10-ownership.md, spec/decisions/ADR-0067-move-out-of-views.md]
covers: [REQ-OWNER-014]
timeout_min: 300
started: 2026-12-24 21:16:17
agent: T558i-impl
---
# T558i — E14.2 — A closure that moves a captured value can be called more than once (repeated drop in safe code)

## Goal
Safe code never drops a value twice through a closure. Reproduced 2026-12-24 with a compiler of HEAD (`check` exit 0, `build` exit 0 at -O0 and -O1):
```
struct R { x: i32 }                       // with a Drop that prints "drop <x>"
fn main() -> i32 { let w = R { x: 7 }; let c = |k: i32| w; let a = c(1); let b = c(2); print("end "); 0 }
```
Output: `end drop 7 drop 7 drop 7`. Expected: a compile error at `c(2)`. With a member that owns memory this is a double free.

Found by T558a-qa round 1 (Follow-ups). The same happens for a body `{ let z = w; }`, `w.take()`, `z.m(w)` and `{ eat(h.v); eat(h.v) }` in one call.
Cause named there: `scan_expr_captures` (`compiler/types/check/exprs.ax`) marks a capture as moved only for a path that is a direct argument of a function call.

## Scope
- Decide from the body, for every form of use, whether it moves the captured value out: result value, `let`, assignment, `return`, `break` value, struct / tuple / array / enum member, method
  receiver by value, method argument, member of a captured struct, `match` and `if let` that move, a nested closure, `move` closures, `?`, `await`. Prefer the move information of the
  ownership pass over a second list of syntax forms, so that a form added later is covered as well.
- A closure that moves a capture out can be called once; a second call, a call in a loop, and passing it where it may be called repeatedly are errors. Reads and `Copy` captures stay callable
  as often as wanted. The programmer needs no annotation; the message names the captured value and says what to write instead.
- Captured generic values follow the rules of T558a (F8 there: a `W<T>` with `T: Copy` in scope stays callable; a bare `T: Copy` waits for T599).

## Acceptance
- [ ] `tests/ui/closure_capture`: one error test for each form above, with the exact code and place; a valid counterpart for each (`Copy`, read only, called once).
- [ ] `tests/run/closure_capture`: drop counts for closures called once, never called, moved into another function, stored in a struct (interp, native, native-O1).
- [ ] `check`, `run` and `build` agree. std, the examples and the compiler still build; every place that had to change is listed in the report.
- [ ] `FIXED-POINT (O1) OK`; the task gate passes; report `_workspaces/reports/T558i-report.md` with exact `## Files changed`.

## Out of scope
- Moves out of views (T588-T590), new closure syntax, `docs/`, `bootstrap/axiom0/`.

## Log
- 2026-12-24 created by orchestrator (T558a-qa round 1; reproduced on HEAD)
- 2026-12-24 architect (unblock-T558a cycle 2): order: after T558a, before T599 (same files). T558a decides captures with `tc_is_copy_here`; a captured bare `T: Copy` is moved until T599, as at HEAD, so no test here may need it twice

- 2026-12-24 (T558a check, round 3): more urgent since T558a. `let c = || { x = b; }; c(); eat(x);` with `b` of a type `W<R>` leaked before and now drops `b` twice; plain structs already do so. Add the case `x = b` in a closure body to the tests.
- 2026-12-24 21:16:17 started (attempt 1) T558i-impl
- 2026-12-24 orchestrator: compiler/mir/async_lower.ax added to paths (a called closure is dropped again after an await)
- 2026-12-25 orchestrator: fix round 1: compiler/lir/builder.ax added (64-capture limit in the closure call). Panic between move and refill of a capture: prefer a hidden drop flag, refusal only as a reported fallback
