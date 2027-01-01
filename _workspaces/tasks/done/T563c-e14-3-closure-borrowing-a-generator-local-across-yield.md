---
id: T563c
title: E14.3 — A closure that borrows a generator local is kept across `yield` and reads dead stack memory
phase: P14-advanced-semantics
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: []
priority: 0
ci_fix: true
status: done
attempts: 1
paths: [compiler/own, compiler/mir/gen_lower.ax, compiler/mir/async_lower.ax, compiler/hir, spec/SPEC-62-generators.md, spec/diagnostics.md, tests/run/generators, tests/ui/generators, tests/run/closure_refill]
spec: [spec/SPEC-62-generators.md]
covers: [REQ-OWNER-014]
started: 2027-01-01 07:57:25
finished: 2027-01-01 09:10:48
---
# T563c — E14.3 — A closure that borrows a generator local is kept across `yield` and reads dead stack memory

## Goal
Safe code with a generator never reads memory of an earlier `next` call.

## Context
Found behind the red Windows CI of `d8bcd71f` (`run/closure_refill/unwind_gen.ax [interp]`: `closure is used up`). T651q is not the
cause: the compiler of `main` at `67a99c38` has the defect, and that test fails at random (interpreter, 4 runs at a time: 302 of 1823
on `main`, 122 of 3816 with `d8bcd71f`). `python _workspaces/reports/T563c/repeat.py <axiomc> tests/run/closure_refill/unwind_gen.ax 30`.

The closure holds the address of a local in the stack frame of the `next` call that made it. The next call runs in another frame.
SPEC-62 AXS-GEN-012 forbids any capability with a generator local as its source to live across `yield`, "or composite containing a
view"; a closure that captures by borrow is such a composite, and the check misses it. `async fn` refuses the same program
(`AX_ASYNC_VIEW_ACROSS_AWAIT`).

Programs in `_workspaces/reports/T563c/`, no flag and no `unsafe`:

| Program | Want | Now |
|---|---|---|
| `count.ax` `let mut c = \|\| -> i32 { n = n + 1; n }; yield c(); yield c(); yield c();` | 11 12 13 | interp 11 12 13; -O0 and -O1 `11 78 78` |
| `dcount.ax` the same, `next` called from other stack depths and after a move | 11 12 13 | `11 5 2`; -O1 two garbage numbers |
| `dbig.ax` reads a field of a captured struct | 6 6 6 | `6 5 2` |
| `dmut.ax` changes a field of a captured struct | 6 7 8 | `6 5 2` |
| `dflag.ax` `w = inc(w)` | 2 3 4, drops d1 d2 d3 d4 | `2 5 2`, drops d1 d4 d1 d2 |
| `dro.ax` captured `Copy` value, only read | 11 11 11 | 11 11 11 |

Two correct results are possible; decide and record it in SPEC-62:
- Preferred (REQ-OWNER-014, the program is the obvious one): when a local is used only through one closure after the capture, the
  closure takes it by move. The state stays movable and the programs above run.
- Otherwise refuse with `AX_GEN_SELF_BORROW_ACROSS_YIELD`; the message names the variable and the closure, and says what to write.

Saving the borrowed local in the state is not enough: the address in the closure still points to the old frame. A right result at one
stack depth proves nothing, so a test calls `next` from two depths and moves the generator between calls.

## Acceptance
- [ ] Each program above gives the wanted output in interp, -O0 and -O1, with and without `--panic unwind`, or is refused as described.
- [ ] No program keeps a borrow of a local across `yield` through a closure inside a struct, tuple, `Option`, `Box`, array or another
      closure, or through a closure passed to a generic function; one test each.
- [ ] `tests/run/closure_refill/unwind_gen.ax` follows the decision; it is not removed without a test of the same program.
- [ ] Generators with parameters captured by a closure, and generic `gen fn`, are covered.
- [ ] `repeat.py` on the changed tests: 0 failures in 60 s. CI of `muse` is green.
- [ ] Report `_workspaces/reports/T563c-report.md` with exact `## Files changed`.

## Out of scope
- Editing `docs/` or `bootstrap/axiom0/`. Running the test again until it passes, or taking it off the CI list.

## Log
- 2027-01-01 created by the review of Claude
- 2027-01-01 07:57:25 started (attempt 1) T563c-impl
- 2027-01-01 09:10:48 accepted by QA -> done
