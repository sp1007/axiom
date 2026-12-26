---
id: T558m
title: E14.2 — A closure with a view capture reaches a thread through a generic function (use after free in safe code)
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T558i]
priority: 10
status: done
attempts: 1
paths: [compiler/own, compiler/types/check, compiler/types/typeck.ax, compiler/traits/solver.ax, tests/ui/thread_capture_escape, tests/run/thread_capture_escape]
spec: [spec/SPEC-30-concurrency.md, spec/SPEC-32-threads-sync.md, spec/SPEC-10-ownership.md]
covers: [REQ-OWNER-014]
timeout_min: 300
started: 2026-12-26 16:23:25
finished: 2026-12-26 22:01:20
---
# T558m — E14.2 — A closure with a view capture reaches a thread through a generic function (use after free in safe code)

## Goal
No thread reads a variable whose owner is gone. Reproduced 2026-12-25; `check` accepts all of them:

| Program | Result |
|---|---|
| `fn go<F: FnOnce<i32> + Send>(f: F) -> JoinHandle<i32> { spawn(f) }`, called with `\|\| w.x` for a local `w` (`g2_gend_read.ax`) | reads 65537 instead of 1 |
| the same with `let o = w; w = step(o)` in the closure (`g2_gen_let.ax`) | drops a garbage value |
| the same with `w.x = ..` (`g2_gen_mut.ax`) | writes into a dead frame |
| a guard whose `Drop` starts the thread: `struct Later<F: FnOnce<i32> + Send> { f: Option<F> }`, `drop` does `spawn(q)`, the closure holds a view of a local (`let old = w; w = step(old)`, or only reads `w.x`) | the thread runs after the frame of `w` is gone; no call of `spawn` is seen at the caller (T558i-qa round 2, finding D) |
| scoped: `scope(\|s\| { let mut w = mk(1); let h = s.spawn(\|\| .. w ..); 0 })` (`g6_let_inner.ax`, `g6_mut_inner.ax`) | the thread runs after `w` was dropped |

The direct forms `spawn(|| ..)`, `spawn(c)` and `spawn(id(|| ..))` are refused correctly.

## Scope
- **First run the programs on the HEAD that contains T558i.** Its fix rounds touch the same code and may have closed a part. What is closed gets only the regression test.
- The decision belongs to the boundary: a value that is given to an unscoped thread, task or fibre may not contain a view of a local, whatever way it took (type parameter, struct field, return value, `Box`, tuple, several generic functions,
  a trait method). Check after the capture modes are final. When a type parameter flows into `spawn` inside a generic function, the caller's concrete argument is checked and the error stands at the caller.
- A `Drop` impl is a function like the others: when the glue of a type gives a type argument to a thread, the concrete argument is checked where the value is made or dropped. Test it with the guard as a local, in a field, in `Option` / `Box`, dropped by `drop(g)`, by assignment and at the end of the scope.
  `tests/run/closure_capture/qa_drop_starts_thread.ax` (T558i) is the right counterpart: that closure owns `w`.
- T558r relies on this check to be complete ("no error" means that a view may stay): what it cannot see through is refused, with the variable named.
- A scoped thread may use variables that outlive the call of `scope`, not variables of the scope closure itself.
- The compiler decides this alone: no new bound, marker or annotation for the user (REQ-OWNER-014). `AX_CONC_ESCAPING_VIEW` names the captured variable and says what to write: move or clone the value into the closure, or declare it before `scope`.
- The same question for `async` tasks (`spawn` of a future), channels and `static mut` / global stores of a closure: test them; fix them here when the cause is the same, otherwise report them.

## Acceptance
- [ ] `tests/ui/thread_capture_escape`: each program of the table, through one and through two generic functions, a struct field, `Box`, and a trait method: exact code and place at the caller. All accepted today.
- [ ] `tests/run/thread_capture_escape` (interp, native, native-O1; exact stdout): the right counterparts: moved captures, `Copy` captures, scoped threads that use outer locals by view and `mut_view`, a generic `go` with an owning closure.
- [ ] No program of `std/`, `examples/`, `compiler/` and `tests/` that is right today is refused.
- [ ] `FIXED-POINT (O1) OK`; memgate PASS; the task gate passes; report `_workspaces/reports/T558m-report.md` with exact `## Files changed`.

## Out of scope
- Calling a closure more than once (T558i), closures in trait default methods (T558j), `docs/`, `bootstrap/axiom0/`.

## Notes
- Programs: `_workspaces/parked/arch-findings-1225/g2_*.ax`, `g6_*.ax`; the cause as the check of T558i read it: `T558i-qa.md` round 1, finding A and "Notes" (`lent` is cleared only for the closure that is itself the argument of `spawn`).

## Log
- 2026-12-25 created by architect (arch-findings-1225; found by the check of T558i, round 1; reproduced)
- 2026-12-26 architect (unblock-T558i, ADR-0070): route through a `Drop` impl added; T558i no longer turns owned captures into views, so it closes none of these programs
- 2026-12-26 16:23:25 started (attempt 1) T558m-impl
- 2026-12-26 22:01:20 accepted by QA -> done
