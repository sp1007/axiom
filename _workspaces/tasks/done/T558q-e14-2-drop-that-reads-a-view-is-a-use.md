---
id: T558q
title: E14.2 — A `Drop` that reads a view runs after the owner is gone (use after drop in safe code)
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T558a]
priority: 10
status: done
attempts: 1
paths: [compiler/own/init.ax, compiler/own/cap.ax, compiler/driver/pipeline.ax, tests/ui/drop_uses_view, tests/run/drop_uses_view]
spec: [spec/SPEC-11-capability.md, spec/SPEC-12-drop.md, spec/decisions/ADR-0070-closure-captures-keep-the-mode-of-typeck.md]
covers: [REQ-OWNER-014]
timeout_min: 240
started: 2026-12-26 09:38:52
finished: 2026-12-26 11:22:28
---
# T558q — E14.2 — A `Drop` that reads a view runs after the owner is gone (use after drop in safe code)

## Goal
Reproduced 2026-12-26 with the compiler of HEAD (`check` accepts):
```
struct R { x: i32 }
impl Drop for R { fn drop(self: mut_view<R>) { print("d"); print_int(self.x as i64); print(" "); } }
struct Vd { v: view<R> }
impl Drop for Vd { fn drop(self: mut_view<Vd>) { print("v"); print_int(self.v.x as i64); print(" "); } }
fn main() -> i32 { let mut w = R { x: 1 }; let g = Vd { v: view(w) }; let z = w; print("end "); 0 }
```
prints `end d1 v1`: `g` reads `w` after it was dropped. With a member that owns memory this reads freed memory. Expected: `AX_CAP_OUTLIVES_OWNER` at `let z = w`.
The same with `drop(w)`, `return w`, `w = other` (conflict code as for any other live view), and with a guard whose `Drop` calls a closure that holds the view (`_workspaces/parked/T558i-round2/a_old_clos_drop_step.ax`, `a_old_view_moved_step.ax`).

## Cause
`own_mark_returned_view_calls` (`compiler/own/init.ax`) sets `CAP_PLACE_DROP_CONTAINER` on every `MIR_STMT_DROP` and `MIR_TERM_DROP` whose type contains a view. `compiler/own/cap.ax` (`cap_stmt_effect`, `cap_term_uses`, and three more readers of the flag)
then says that the drop is no use of the viewed owners. This is right for `Vec<view<R>>` and for a struct without a `Drop` of its own (ADR-0059 A4), wrong when a user `Drop` runs that can read the view.

## The rule (SPEC-11 AXS-CAP-009, ADR-0070 D4)
Set the flag only when no `Drop` impl that runs can read a view in the value. New function in `compiler/own/init.ax`, `own_drop_reads_view(thir, hir, ty)`, with an answer kept by type for the run of the checker:
- a type without a view in it: no. A `view`, `mut_view`, slice view or raw pointer itself: no (nothing runs).
- a struct or enum **with a `Drop` impl** (lookup as in `compiler/mir/drop.ax`: `drop_find_impl_fn_with_thir`; make no second lookup): yes when
  - a field *as declared* contains a view that does not come from a type parameter (`struct Vd { v: view<R> }`), or
  - a type argument contains a view and its type parameter has a bound on the `Drop` impl or on the type (`impl<F: FnOnce<i32>> Drop for Later<F>`), inline or in `where`; `Copy`, `Send` and `Share` do not count, because they have no methods.
  An unbounded `T` cannot be read by the impl, only moved or dropped: go on with the parts below.
- then the parts whose own drop runs: fields, payloads of all variants, tuple and array elements, type arguments (`Box<Vd>`, `Vec<Vd>`), captures of a closure in mode `CAP_MOVE`, the state of a coroutine. Yes when one of them says yes.
- recursion: a type that is being asked counts as "no" for itself. A trait object whose type can hold a view, and a type that the check cannot see through: yes. No depth limit that ends in "no".
In a generic function the answer for a bare `T` is given by the check of the instance (T558k).

**A value that was moved away is not dropped.** The drop at the end of the scope stays in the MIR as a possible drop: `eat(g); let z = w;` and `drop(g); let z = w;` must be accepted, a move of `g` on one path only is a use. Use the move information of `own/init.ax`; do not set the flag from the source order.

Other readers of the flag and paths to test: assignment over the guard (`g = other` drops the old one), `MIR_TERM_SUSPEND` and the cancellation of a future that holds a guard, unwinding under `--panic unwind` (unwind edges are no uses today: a panic between `let z = w` and the end of the scope must not read `w` either;
since `let z = w` is now refused when the normal path drops `g`, look for a case where only the unwind path does).

## Message
`AX_CAP_OUTLIVES_OWNER` at the move or drop of `w`; label at `g`: `` `g` reads `w` when it is dropped ``. Help, with the names filled in: ``drop `g` first: write `drop(g);` before this line``. When the owner dies at the end of its scope because it is declared later than `g`: ``declare `w` before `g` ``.
No annotation, no new code, nothing for the user to remember (REQ-OWNER-014).

## Acceptance
- [ ] `tests/ui/drop_uses_view`: the program above; `drop(w)`, `return w`, `w = other`, an owner declared after the guard; a guard with a closure (`F: FnOnce`, `FnMut`); the guard in a field, tuple, array, `Option`, `Box`, `Vec`; a generic guard with a bound, inline and in `where`; a guard moved on one path only; a guard across `await`. Exact code, place and help. All accepted today.
- [ ] `tests/run/drop_uses_view` (interp, native, native-O1; exact stdout): the right order; `drop(g)` and `eat(g)` before the move; `Vec<view<R>>`, `Option<view<R>>`, `Box<view<R>>`, `HashMap` with views and a struct without `Drop` whose owner goes first; a guard in an inner block; the text of each help, followed literally.
- [ ] No program of `std/`, `examples/`, `compiler/` and `tests/` that is right today is refused. If a std container is, because its `Drop` impl has a bound it does not need, report it as an error of this rule and refine the rule (does the impl body call a method of the bound?), do not change the program.
- [ ] `check` time of the compiler sources does not rise by more than 1 %.
- [ ] `FIXED-POINT (O1) OK`; memgate PASS; the task gate passes; report `_workspaces/reports/T558q-report.md` with exact `## Files changed`.

## Out of scope
- The modes of closure captures (T558i, T558r), threads (T558m), `docs/`, `bootstrap/axiom0/`.

## Notes
- Keep the edits in `compiler/own/init.ax` close to `own_mark_returned_view_calls`: the parked patch of T558i changes other functions of the same file. It is no prerequisite, and T558i does not wait for this task.

## Log
- 2026-12-26 created by architect (unblock-T558i, ADR-0070; found by the third check of T558i, finding F; reproduced with HEAD)
- 2026-12-26 07:49:36 started (attempt 1) T558q-impl
- 2026-12-26 09:38:22 requeue: restart (not charged: attempt refunded)
- 2026-12-26 09:38:52 started (attempt 1) T558q-impl
- 2026-12-26 11:22:28 accepted by QA -> done
