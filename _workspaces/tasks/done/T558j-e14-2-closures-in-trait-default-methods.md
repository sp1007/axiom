---
id: T558j
title: E14.2 — Closures in trait default methods call the wrong generic instance or none
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T558a, T558i]
priority: 11
status: done
attempts: 1
paths: [compiler/driver/pipeline.ax, compiler/mir/builder.ax, compiler/types/check, compiler/own, tests/run/closure_default_method, tests/ui/closure_default_method]
spec: [spec/SPEC-10-ownership.md, spec/decisions/ADR-0067-move-out-of-views.md]
covers: [REQ-OWNER-014]
timeout_min: 300
started: 2026-12-29 13:20:21
finished: 2026-12-29 14:45:00
---
# T558j — E14.2 — Closures in trait default methods call the wrong generic instance or none

## Goal
A closure inside a trait default method behaves like the same code without the closure, for every implementing type, in `run` and `build`.

Reproduced 2026-12-24 with a compiler of HEAD:
```
struct R { x: i32 }                       // with a Drop that prints
struct W<T> { v: T }
fn show<T>(t: T) { print("show ") }
trait Go { fn go(self: Self) { let c = || show(self); c(); } }
impl<T> Go for W<T> {}
impl Go for i64 {}
// main: 5 (i64), W<i32> { v: 1 } and W<R> { v: R { x: 7 } } each call .go()
```
- `build` (-O0 and -O1): `AX_LINK_UNDEFINED_SYMBOL: show`. `run`: all three calls run, but the `R` is never dropped.
- With `show(self)` called directly, `run` and `build` are correct (`R` dropped once).

Found by T558a (report, "Found, not caused by this task", points 1 and 2):
1. Silent wrong code: when an instance of the callee exists already, native code of the closure for `W<i32>` runs the instance for `W<R>`, destructor of `R` included. `run` is correct there.
2. A closure in a default method that calls a method of the trait on `self`: `unresolved function call` in `run`, `AX_LINK_UNDEFINED_SYMBOL` in `build`.

## Scope
- The body of a closure in a default method is specialised per implementing type and per type argument, exactly like the method body (symbol, substitution, queue of instances, drop glue).
  Look for one mechanism for both instead of a second list of cases.
- Nested closures, closures that capture `self` by view and by value, closures passed on or returned, async default methods, supertraits, associated types, impls from another module.
- If a case stays unsupported, it is a compile error with a clear text: never a link error, never another instance.

## Acceptance
- [ ] `tests/run/closure_default_method`: the program above and one for each point of the scope with several implementing types; values, sizes and drop counts are printed and equal in interp, native and native-O1.
- [ ] A test in which the callee has instances for two types already (point 1) fails at HEAD and passes now.
- [ ] `FIXED-POINT (O1) OK`; the task gate passes; report `_workspaces/reports/T558j-report.md` with exact `## Files changed`.

## Out of scope
- Capability checks in default bodies (T591), values of an associated type (T599), `docs/`, `bootstrap/axiom0/`.

## Log
- 2026-12-24 created by orchestrator (T558a report round 2; reproduced on HEAD)
- 2026-12-24 architect (unblock-T558a cycle 2): depends unchanged. `pipeline.ax` is shared with T651b, which goes first. Calls on `self` whose result is `Self.Item` belong to T599
- 2026-12-29 13:20:21 started (attempt 1) T558j-impl
- 2026-12-29 14:45:00 accepted by QA -> done
