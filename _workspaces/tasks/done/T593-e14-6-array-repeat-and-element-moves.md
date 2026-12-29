---
id: T593
title: E14.6 — `[e; N]` requires `Copy`; a value cannot be moved out of an array element
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T589, T590, T558l]
priority: 12
status: done
attempts: 1
paths: [compiler/own, compiler/mir/builder.ax, compiler/mir/drop.ax, compiler/types/check, std, tests/run/array_repeat_own, tests/ui/array_repeat_own, tests/run/array_move]
spec: [spec/SPEC-10-ownership.md, spec/SPEC-12-drop.md, spec/decisions/ADR-0067-move-out-of-views.md]
covers: [REQ-CAP-018]
started: 2026-12-29 22:00:40
finished: 2026-12-29 22:28:01
---
# T593 — E14.6 — `[e; N]` requires `Copy`; a value cannot be moved out of an array element

## Goal
SPEC-10 AXS-OWN-008 for owner-like types (predicate of T589). At HEAD `ca4bba63`, with `R: Drop`:
| Program | HEAD |
|---|---|
| `let a = [mut_view(x); 2]; *a[0] = 1; *a[1] = 2;` | accepted: two live `mut_view`s of one `i32` in safe code |
| `[R { x: 1 }; 2]`, `[r; 1]`, `[R { x: 1 }; 0]` | `AX_VERIFY_MISSING_DROP` at the function, an internal check |
| `fn f<T>(t: T) { let a = [t; 2]; }`, called with `R` | `check` accepts; `build` fails with the internal check and no location |
| `let s = [R { x: 1 }, R { x: 2 }]; let a = s[i];` | accepted: the other element is never dropped |

## Scope
- `[e; N]`: `N >= 2` or a const parameter `N` with an owner-like element is `AX_TRAIT_UNSATISFIED_BOUND` at `e`; `N == 1` moves `e`; `N == 0` evaluates `e` and drops it once.
- Moving an owner-like element out by index, constant or not, also as `s[i].f` and by a pattern on `s[i]`, is `AX_MOVE_OUT_OF_PLACE`. Array patterns, whole-array moves and
  iteration by value keep working.
- std: fix every body the check reports.

## Acceptance
- [ ] `tests/ui/array_repeat_own`: all rejected forms at the right span; the generic form is rejected by `check`.
- [ ] `tests/run/array_repeat_own` (interp, native, native-O1; exact stdout): `N == 1` and `N == 0` with a droppable element, `T: Copy` in a generic body, `view(s[i])`, `s[i].n` with a `Copy` field.
- [ ] `FIXED-POINT (O1) OK`; `memgate` PASS.
- [ ] Full task gate passes, failing ids within `_workspaces/baseline-failures.txt`, `0 WEAK-NATIVE` for the new tests.
- [ ] Report `_workspaces/reports/T593-report.md` with exact `## Files changed`.

## Out of scope
- Element-level move tracking (REQ-OWN-049, post-v1). Plain non-`Copy` structs without destructor (T594).

## Log
- 2026-12-22 created by architect (unblock-T558a, ADR-0067)
- 2026-12-25 architect (arch-findings-1225): depends += T558l, which refuses the last row of the table for every element that needs a drop; here remain `[e; N]` and `mut_view` elements
- 2026-12-26 architect (unblock-T558l): array destructuring patterns (`let [x, y] = a`) are implemented by T558s (not a prerequisite for T593; if T558s is not yet done, T593 only preserves whole-array moves and iteration by value)
- 2026-12-29 22:00:40 started (attempt 1) T593-impl
- 2026-12-30 architect unblock: paths extended for old array_move test; check stays.
- 2026-12-29 22:28:01 accepted by QA -> done
