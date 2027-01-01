---
id: T563d
title: E14.3 — `yield` as the last line of a loop or `if` body is accepted; generator borrow errors have a text
phase: P14-advanced-semantics
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T563c]
priority: 1
status: done
attempts: 1
paths: [compiler/mir, compiler/types, compiler/hir, compiler/own/unsafe.ax, compiler/diag, tests/run/generators, tests/ui/generators]
spec: [spec/SPEC-62-generators.md]
covers: [REQ-OWNER-014]
started: 2027-01-01 10:03:30
finished: 2027-01-01 16:15:59
---
# T563d — E14.3 — `yield` as the last line; readable generator errors

## Goal
The obvious generator loop compiles, and a refused generator says what is wrong and what to write.

## Context
Found in the review of T563c (`fe99a837`); both are older than it.

1. `yield` without `;` as the last line of a nested block is an internal verifier error, `AX_VERIFY_TYPE_MISMATCH: assignment type
   mismatch`, in the whole compiler pipeline (interp and native):

   ```
   gen fn work() -> Yield<i32> {
       for v in 0..3 {
           yield v
       }
   }
   ```
   The same for `while` and for `if true { yield 2 }`. With `yield v;` it runs, and so does `yield` as the last line of the
   function body itself. A newline ends a statement, so both spellings mean the same.
2. `AX_GEN_SELF_BORROW_ACROSS_YIELD` and `AX_GEN_VIEW_ACROSS_YIELD` print `error[CODE]: ` with nothing after the colon
   (`gen_emit_diag` in `compiler/own/unsafe.ax`). T563c asked for the name of the variable and of the closure, and what to write.
   Say which value is held, which local it borrows, and the remedy: make the closure again after the `yield`, or change the local
   directly. Other codes of `gen_emit_diag`: check them too.

## Acceptance
- [ ] `tests/run/generators`: `yield` as the last line of `for`, `while`, `loop`, `if`/`else`, `match` arm and plain block, with a
      droppable local in the block; interp, -O0, -O1, exact stdout.
- [ ] `tests/ui/generators`: the exact text of both errors for a closure, a `view` and a struct that holds a closure.
- [ ] No diagnostic of the generator checker has an empty text (a test over all its codes).
- [ ] Report `_workspaces/reports/T563d-report.md` with exact `## Files changed`.

## Out of scope
- Editing `docs/` or `bootstrap/axiom0/`.

## Log
- 2027-01-01 created by the review of Claude
- 2027-01-01 10:03:30 started (attempt 1) T563d-impl
- 2027-01-01 16:15:59 accepted by QA -> done
