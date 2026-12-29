---
id: T589
title: E14.6 — Reject moves out of a `view` (double drop in safe code)
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T588]
priority: 11
status: done
attempts: 1
paths: [compiler/own, compiler/diag, compiler/mir/drop.ax, std, tests/run/move_out_view, tests/ui/move_out_view, tests/ui/match_view/mut_binding_through_view_help.test, tests/run/derive_trait_method, tests/run/layout_fwd_pointee]
spec: [spec/SPEC-11-capability.md, spec/SPEC-50-unsafe-ub-ffi.md, spec/diagnostics.md, spec/decisions/ADR-0067-move-out-of-views.md]
covers: [REQ-CAP-024, REQ-OWNER-014]
timeout_min: 300
started: 2026-12-29 17:40:55
finished: 2026-12-29 20:37:27
---
# T589 — E14.6 — Reject moves out of a `view` (double drop in safe code)

## Goal
Close a memory-safety hole present at HEAD: a value that is not `Copy` can be moved out through a `view` in safe code and is then dropped twice.
A `match p.r` that only reads its bindings stays valid without `view(...)` (rule 4, T588, REQ-OWNER-013). Rule: SPEC-11 AXS-CAP-012 rules 1 and 4, new diagnostic `AX_MOVE_OUT_OF_PLACE`.

Reproduced at HEAD `ca4bba63` (check, run and native all accept; `R` drops twice or three times):
```
struct R { x: i32 }
impl Drop for R { fn drop(self: mut_view<Self>) { print("drop\n") } }
struct S { r: R, n: i32 }
```
```
fn f1(p: view<R>) { let a = *p; }
fn f2(p: view<S>) { let a = p.r; let b = p.r; }
fn f3(p: view<S>) { let mut i = 0; while i < 2 { eat(p.r); i = i + 1 } }
fn f4(p: view<[R]>) { let a = p[0]; }
fn f5(p: view<Option<R>>) { match *p { Option.Some(a) => eat(a), Option.None => {} } }
fn dup<T>(p: view<T>) -> T { *p }
```
The same happens in methods (`self.r` with `self: view<Self>`), with a view stored in a struct (`h.v.r`) or tuple (`*t.0`) and for a local `view(r)`.

## Scope
- One predicate "owner-like type" in `compiler/own` (AXS-CAP-012): non-`Copy` and, by value and transitively, with a destructor, a `mut_view`, a closure, a
  coroutine, an owned `dyn` value, or a type parameter without `Copy` in scope. Linear on nested types (cache it as T558a does for `Copy`). T590 and T593 reuse it.
- Every by-value use of an owner-like place whose path goes through a `Deref` of a `view` is `AX_MOVE_OUT_OF_PLACE`: load, argument, return, aggregate
  operand, by-value use of a pattern binding, closure capture by value. The help names `view(place)` and `clone()`. Raw-pointer paths stay as they are.
- The check runs on generic bodies and, through the per-instance check of T558a, on concrete instances.
- std: fix every body the check reports. Use a `T: Copy` bound, `clone()`, or a raw read in `unsafe` where ownership really moves; state each case in the report.

## Acceptance
- [ ] `tests/ui/move_out_view`: every form above and in the Goal is rejected at the right span, one error per move; `dup<T>` is rejected without a bound.
- [ ] No program that only reads a pattern binding is rejected; for `eat(q)` the error is at `eat(q)`, not at the `match`.
- [ ] The help of every new error shows the exact replacement text for that place (REQ-OWNER-014).
- [ ] A struct that stores a `mut_view<i32>` cannot be duplicated with `*p` (two live `mut_view`s of one `i32` at HEAD).
- [ ] `tests/run/move_out_view` (interp, native, native-O1; exact stdout): the valid counterparts (`T: Copy`, `clone()`, `match p.r` with bindings that are only read, `match view(p.r)`, `_` patterns, `Copy` fields
  of a droppable struct, a method call on `p.r`) work and drop each `R` once.
- [ ] The std tuple impls no longer move elements out of views: `(1, d) == (1, e)` with droppable `d`, `e` drops each once (today each twice; reproduced 2026-12-23), also for `cmp`, `hash` and a
  derived generic `W<T>` with `T = (i32, D)`.
- [ ] Mutation proof in the QA report: with the check disabled the new ui tests fail.
- [ ] `FIXED-POINT (O1) OK`; `memgate` PASS.
- [ ] Full task gate passes, failing ids within `_workspaces/baseline-failures.txt`, `0 WEAK-NATIVE` for the new tests.
- [ ] Report `_workspaces/reports/T589-report.md` with exact `## Files changed`.

## Out of scope
- `mut_view` places (T590), array elements and `[e; N]` (T593), plain non-`Copy` structs without destructor (T594).

## Notes
- `AX_MOVE_OUT_OF_PLACE` is defined in `compiler/diag/code.ax` by T558l (if already present when T589 runs, reuse it).
- `compiler/` has few droppable types (`Arena`, `CoffBuf`, `ObjModel`, `Vec`, `String`, `Box`). If a compiler file outside `paths:` breaks the rule, ask the
  orchestrator to extend `paths:` instead of weakening the check.
- The number of explained codes and the list of codes are pinned by tests; search `tests` for the last added code.
- axiom0 has no such check; the compiler sources must still compile with it.

## Log
- 2026-12-22 created by architect (unblock-T558a, ADR-0067)
- 2026-12-23 architect (arch-followups-1223): acceptance for the std tuple impls (T558b-qa follow-up)
- 2026-12-23 orchestrator: read-only `match p.r` stays valid (ADR-0067 D3 amended, REQ-OWNER-013)
- 2026-12-29 17:40:55 started (attempt 1) T589-impl
- 2026-12-30 architect unblock: paths extended with the one pinned-help test file; help wording per REQ-OWNER-014 stays.
- 2026-12-30 architect: QA FAIL on two old tests moving T out of view; paths extended to fix tests, check stays.
- 2026-12-29 20:37:27 accepted by QA -> done
