---
id: T599g
title: E14.6 — Obvious spellings around `let`, `if` and `panic` are accepted
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T558i, T558n]
priority: 15
status: done
attempts: 1
paths: [compiler/types/check, compiler/types/typeck.ax, compiler/own, compiler/mir/builder.ax, tests/run/obvious_flow, tests/ui/obvious_flow, tests/mir]
spec: [spec/SPEC-03-core-semantics.md, spec/SPEC-10-ownership.md]
covers: [REQ-OWNER-014]
started: 2027-01-01 03:39:31
finished: 2027-01-01 09:53:09
---
# T599g — E14.6 — Obvious spellings around `let`, `if` and `panic` are accepted

## Goal
These correct programs are refused (reproduced 2026-12-25, except the fourth: T799j, section 9):

| Program | Error today |
|---|---|
| `let x: i32`, then `if b { x = 1 } else { x = 2 }` (`let_arms.ax`) | `AX_TYPE_ASSIGN_IMMUTABLE` |
| `fn f(b: bool) -> i32 { if b { return 1 }` newline `panic("no") }`, also `fn f() -> i32 { panic("no") }` (`panictail.ax`, `panictail2.ax`) | `AX_INIT_USE_UNINIT` |
| `let H { k, .. } = h`, then `h.v`, with `k` a `Copy` field (`patuse.ax`); the same pattern in `match` is right | `AX_MOVE_USE_AFTER_MOVE` |
| `print_int(if c { 1 } else { 0 })` | the literals become `i32`, `i64` is expected |

## Scope
- SPEC-03 AXS-SEM-045: a `let` without `mut` and without a value may be assigned at most once on every path. Decide it with the flow facts of the ownership pass (an assignment to a place that may already be initialised), not by counting assignments in the text. In a loop: declared
  outside, assigned inside is an error; declared inside is right. Captured by a closure and assigned there: an error that says `let mut x`.
- A value of type `never` ends the path: as the last expression, in one arm of `if` or `match`, as an argument, for `panic`, `return`, `break`, `continue`, an endless `loop` and every function `-> never`, of the user too. No missing return value and no unreachable code warning
  for the last one.
- A destructuring `let` moves only the parts that it binds by value and that are not `Copy`, as `match` does. `let H { k, .. } = make()` still drops the rest of the temporary once.
- The expected type reaches both arms of `if`, all arms of `match` and the end of a block, for literals and for `Option.None`, empty arrays and closures.

## Acceptance
- [ ] `tests/run/obvious_flow` (interp, native, native-O1; exact stdout, with droppable values and drop counts): every row and every point of the Scope. All fail today.
- [ ] `tests/ui/obvious_flow`: a second assignment on a path, in a loop, a read before the assignment on one path, a missing arm; each message says what to write.
- [ ] `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`; the task gate passes; report `_workspaces/reports/T599g-report.md` with exact `## Files changed`.

## Out of scope
- `v[i]` for `Vec` and the implicit view of an argument: larger language questions, listed in `T799j-codegen.md` section 9. `docs/`, `bootstrap/axiom0/`; sources that axiom0 compiles keep the old spelling.

## Notes
- Programs: `_workspaces/parked/arch-findings-1225/`.

## Log
- 2026-12-25 created by architect (arch-findings-1225; found by T799j, T651b, T558i)
- 2027-01-01 03:39:31 started (attempt 1) T599g-impl

- 2027-01-01 architect: paths extended per QA FAIL round 0 (golden MIR).
- 2027-01-01 09:53:09 accepted by QA -> done
