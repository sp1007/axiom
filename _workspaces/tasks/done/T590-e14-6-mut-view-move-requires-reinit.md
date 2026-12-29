---
id: T590
title: E14.6 — A move out of a `mut_view` place must be re-initialised on every path; unwinding with an open hole aborts
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T589]
priority: 11
status: done
attempts: 1
paths: [compiler/own, compiler/mir/drop.ax, compiler/mir/builder.ax, std, tests/run/mut_view_hole, tests/ui/mut_view_hole, tests/run/own_mut_view_fields, tests/windows-only.list, tests/run/unsafe/oracle_ub_alias]
spec: [spec/SPEC-11-capability.md, spec/SPEC-12-drop.md, spec/SPEC-54-panic-unwinding.md, spec/decisions/ADR-0067-move-out-of-views.md]
covers: []
timeout_min: 300
started: 2026-12-29 20:55:36
finished: 2026-12-29 22:00:34
---
# T590 — E14.6 — A move out of a `mut_view` place must be re-initialised on every path; unwinding with an open hole aborts

## Goal
T445 made a move out of a `mut_view` place legal when the place is assigned again, but nothing requires the assignment, and the owner in the caller drops
the moved value again. Rule: SPEC-11 AXS-CAP-012 rules 2 and 3.

Reproduced at HEAD `ca4bba63` (accepted; double drop in interp and native):
```
struct R { x: i32 }
impl Drop for R { fn drop(self: mut_view<Self>) { print("drop\n") } }
struct S { r: R, n: i32 }
```
```
fn g1(p: mut_view<S>) { let a = p.r; }                                    // never assigned again
fn g2(p: mut_view<S>, c: bool) { let a = p.r; if c { p.r = mk(); } }      // only on one path, also with an early return
fn g3(p: mut_view<S>) { let a = p.r; see(view(*p)); p.r = mk(); }         // the moved value is read
fn g4(p: mut_view<S>) { p.r = boom(p.r); }                                // boom panics, --panic unwind, catch_unwind in the caller
```

## Scope
- Forward data flow over the place states that exist already (`compiler/own/init.ax`, `move.ax`), for owner-like types (predicate of T589): at every function exit each
  moved path behind a `mut_view` must be initialised again, else `AX_MOVE_OUT_OF_PLACE` at the move with a note at the exit.
- While a hole is open: reading, viewing or moving the path, a prefix or a sub-place, and passing on or returning a capability that covers it, is
  `AX_MOVE_USE_AFTER_MOVE`; `await` or `yield` is `AX_MOVE_OUT_OF_PLACE`. Disjoint fields stay usable. The bodies of closures that capture by `mut_view` follow the same rule.
- Unwinding: a cleanup path that leaves the function with an open hole aborts the process. Use the drop flags of T445; no cost on the normal path.
- A pattern binding through a `mut_view` that is only read opens no hole (AXS-CAP-012 rule 4, T588).
- std: fix every body the check reports.

## Acceptance
- [ ] `tests/ui/mut_view_hole`: g1, g2 (both variants), g3, a loop, a nested field, a `match` arm that does not assign, a call that receives the holed `mut_view`,
  an `await` in the hole.
- [ ] `tests/run/mut_view_hole` (interp, native, native-O1): `p.r = f(p.r)`, swap of two fields, assignment on both branches, assignment of a parent
  after moving a sub-place; each value dropped once. `tests/run/own_mut_view_fields` passes; a test there that breaks the rule is listed with the reason before it is changed.
- [ ] g4 with `--panic unwind`: the process aborts and `drop` is printed at most once for the value; with the default panic mode nothing changes.
- [ ] `FIXED-POINT (O1) OK`; `memgate` PASS.
- [ ] Full task gate passes, failing ids within `_workspaces/baseline-failures.txt`, `0 WEAK-NATIVE` for the new tests.
- [ ] Report `_workspaces/reports/T590-report.md` with exact `## Files changed`.

## Out of scope
- Safe `mem.replace` / `mem.take`. Raw-pointer places.

## Log
- 2026-12-22 created by architect (unblock-T558a, ADR-0067)
- 2026-12-29 20:55:36 started (attempt 1) T590-impl
- 2026-12-30 architect unblock: paths extended for the violating old test and windows-only entries; check stays.
- 2026-12-30 architect: QA FAIL on old peek<T> test missed by T589; paths extended, check stays.
- 2026-12-29 22:00:34 accepted by QA -> done
