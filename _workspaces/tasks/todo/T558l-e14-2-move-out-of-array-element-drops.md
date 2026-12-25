---
id: T558l
title: E14.2 — A value moved out of an array element is dropped twice after an await, and the other elements leak
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T558i]
priority: 10
status: todo
attempts: 0
paths: [compiler/mir/async_lower.ax, compiler/mir/drop.ax, compiler/own, tests/run/array_move, tests/ui/array_move]
spec: [spec/SPEC-10-ownership.md]
covers: [REQ-OWNER-014]
---
# T558l — E14.2 — A value moved out of an array element is dropped twice after an await, and the other elements leak

## Goal
Every element of an array is dropped exactly once, also when one element was moved out. Today, in safe code (found by the QA of T558i, old defects):
- `async fn`: `let c = [mk(1)]; let r = c[0];` followed by an `.await` drops the element twice; the same with `eat(c[0])`, `c[0].u` and a closure stored in an array. `al_local_init_at` does not see a move out of an element.
- everywhere: `let a = [mk(1), mk(2)]; let r = a[0];` never drops element 2.

## Scope
- SPEC-10 AXS-OWN-008 (ADR-0067 D4) decides: a non-`Copy` element cannot be moved out by index, constant or computed; `let r = a[0]`, `eat(c[0])`, `c[0].u` and a pattern on `a[i]` are `AX_MOVE_OUT_OF_PLACE`. This task enforces it now for every
  element type that needs a drop (closures and `Box` included), in `check`, `run` and `build`. The message says what to write: `view(a[0])`, `a[0].clone()`, or taking the array apart (`let [x, y] = a`).
- What stays accepted is right: whole-array moves, array patterns that move one, some or all elements, iteration by value, and a call of a closure in an array that does not use it up. The elements that no name takes are dropped.
- All places that decide "is this local still initialized" use the same facts: ordinary functions, `async fn`, generators, closures, unwinding.

## Acceptance
- [ ] `tests/ui/array_move`: each refused form with exact code, place and the replacement text; all accepted today.
- [ ] Drop counts are exactly one per element for elements taken by an array pattern: first, middle and last; several; on one path only; in a loop; arrays in structs, tuples and nested arrays; `Box` elements; before, between and after awaits; a cancelled future; `--panic unwind`.
  Interpreter and native, `-O0` and `-O1`.
- [ ] No program of `std/`, `examples/`, `compiler/` and `tests/` that is right today is refused.
- [ ] `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`, memgate PASS, task gate passes; report `_workspaces/reports/T558l-report.md` with exact `## Files changed`.

## Notes
- Programs: `_workspaces/parked/T558i-findings/A_arr_plain.ax`, `A_async_arr_plain.ax`, `a_async_arr.ax`. Related: T588 (moves out of a view).

## Log
- 2026-12-25 created by orchestrator (found by the QA of T558i)
- 2026-12-25 architect (arch-findings-1225): scope aligned with AXS-OWN-008, which already forbids moving out by index. T593 keeps `[e; N]` and the owner-like types without a drop (`mut_view`) and follows this task
