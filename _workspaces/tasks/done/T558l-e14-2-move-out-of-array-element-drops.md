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
status: done
attempts: 1
paths: [compiler/diag, compiler/mir/async_lower.ax, compiler/mir/drop.ax, compiler/own, tests/run/array_move, tests/ui/array_move, tests/ui/closure_capture/element_err.ax, tests/ui/own_index_moved/qa_explicit_drop_then_index_write.ax]
spec: [spec/SPEC-10-ownership.md, spec/diagnostics.md]
covers: [REQ-OWNER-014]
started: 2026-12-26 12:49:50
unblocks: 1
finished: 2026-12-26 14:57:58
---
# T558l — E14.2 — A value moved out of an array element is dropped twice after an await, and the other elements leak

## Goal
Every element of an array is dropped exactly once, also when code attempts to move an element out by index. Today, in safe code (found by the QA of T558i, old defects):
- `async fn`: `let c = [mk(1)]; let r = c[0];` followed by an `.await` drops the element twice; the same with `eat(c[0])`, `c[0].u` and a closure stored in an array. `al_local_init_at` does not see a move out of an element.
- everywhere: `let a = [mk(1), mk(2)]; let r = a[0];` never drops element 2.

## Scope
- Define `AX_MOVE_OUT_OF_PLACE` in `compiler/diag/code.ax` (next free code id, with `diag_code_name` and `diag_code_default_message`; reused by T589, T590, T593).
- SPEC-10 AXS-OWN-008 (ADR-0067 D4) decides: a non-`Copy` element cannot be moved out by index, constant or computed; `let r = a[0]`, `eat(c[0])`, `c[0].u` and a pattern on `a[i]` are `AX_MOVE_OUT_OF_PLACE`. This task enforces it now for every
  element type that needs a drop (closures and `Box` included), in `check`, `run` and `build`. The help message suggests only forms that compile today: `view(a[0])` or `a[0].clone()` (REQ-OWNER-014; `let [x, y] = a` is added to the help by T558s once array patterns exist).
- What stays accepted is right: whole-array moves, moving an array out of a struct or tuple, conditional whole-array moves, iteration by value, `view(a[i])`, `a[i].clone()`, reading a `Copy` field (`a[i].n`), and a call of a closure in an array that does not use it up.
- All places that decide "is this local still initialized" use the same facts: ordinary functions, `async fn`, generators, closures, unwinding (`compiler/own`, `compiler/mir/drop.ax`, `compiler/mir/async_lower.ax`).

## Acceptance
- [ ] `tests/ui/array_move`: each refused form (`let r = a[0]`, `let r = a[i]`, `eat(c[0])`, `c[0].u`, pattern on `a[i]`, moving a closure out of an array, both in plain `fn` and `async fn`) with exact code `AX_MOVE_OUT_OF_PLACE`, place and replacement text (`view(...)` / `.clone()`); all accepted today.
- [ ] `tests/run/array_move`: drop counts are exactly one per element for valid array operations — whole-array moves (unconditional, on one path only, in a loop, arrays in structs, tuples and nested arrays), `Box` elements, `view(a[i])`, `a[i].clone()`, `Copy` field read `a[i].n`, iteration by value, non-consuming calls of a closure in an array; before, between and after awaits; a cancelled future; `--panic unwind`.
  Interpreter and native, `-O0` and `-O1`.
- [ ] No program of `std/`, `examples/`, `compiler/` and `tests/` that is right today is refused.
- [ ] `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`, memgate PASS, task gate passes; report `_workspaces/reports/T558l-report.md` with exact `## Files changed`.

## Out of scope
- Array destructuring patterns (`let [x, y] = a`, split to T558s).
- `[e; N]` and owner-like types without a drop such as `mut_view` (T593); plain non-`Copy` structs without destructor (T594).

## Notes
- Programs: `_workspaces/parked/T558i-findings/A_arr_plain.ax`, `A_async_arr_plain.ax`, `a_async_arr.ax`. Related: T588 (moves out of a view), T589 (`AX_MOVE_OUT_OF_PLACE` for views), T558s (array destructuring patterns).

## Log
- 2026-12-25 created by orchestrator (found by the QA of T558i)
- 2026-12-25 architect (arch-findings-1225): scope aligned with AXS-OWN-008, which already forbids moving out by index. T593 keeps `[e; N]` and the owner-like types without a drop (`mut_view`) and follows this task
- 2026-12-26 12:39:51 started (attempt 1) T558l-impl
- 2026-12-26 12:44:43 block: AX_MOVE_OUT_OF_PLACE missing in compiler/diag/code.ax (outside paths, planned in T589) and array patterns (let [x, y] = a) not implemented in parser/HIR/typeck/MIR builder
- 2026-12-26 architect (unblock-T558l): added `compiler/diag` to `paths:` so T558l defines `AX_MOVE_OUT_OF_PLACE`; split array destructuring patterns (`let [x, y] = a`) and their drop-count matrix to follow-up task T558s so T558l closes the safe-code double-drop/leak bug immediately without suggesting unimplemented syntax
- 2026-12-26 12:48:10 unblocked (cycle 1) 
- 2026-12-26 12:49:50 started (attempt 1) T558l-impl
- 2026-12-26 14:57:58 accepted by QA -> done
