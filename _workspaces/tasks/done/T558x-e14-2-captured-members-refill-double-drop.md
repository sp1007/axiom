---
id: T558x
title: E14.2 — A closure that refills two members of one captured variable drops a value twice on unwind
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T558o]
priority: 0
status: done
attempts: 1
paths: [compiler/mir/drop.ax, compiler/mir/builder.ax, compiler/mir/lower/control.ax, compiler/own/cap.ax, compiler/own/unsafe.ax, tests/run/closure_refill, tests/ui/closure_capture, tests/windows-only.list]
spec: [spec/SPEC-54-panic-unwinding.md]
covers: []
started: 2026-12-31 23:04:36
finished: 2027-01-01 00:21:38
---
# T558x — E14.2 — A closure that refills two members of one captured variable drops a value twice on unwind

## Goal
After a panic in a closure that refills captured places, every value is dropped exactly once, however many members of one
variable the closure refills. A form that cannot be made right is refused, as before T558o.

## Context
Found in the review of T558o (`81e96c90`), which is not imported into `main` until this is fixed. Programs in
`_workspaces/reports/T558x/`, run with `--panic unwind`; the interpreter, `-O0` and `-O1` agree unless noted:

| program | expected drops | got |
|---|---|---|
| `two_second.ax`: `h.v` and `h.other` refilled, the second call panics in the second refill | `d1 d20 \| d2 d21 d3` | `d1 d20 \| d2 d21 d21` (21 twice, 3 never) |
| `nested2.ax`: `k.h.v` and `k.z` refilled, the second call panics in the first refill | `d1 d30 \| d2 d50 d31` | `d1 d30 \| d2 d50` (31 never) |
| `heap.ax`: the same with two `Vec` members | exit 101, each vector freed once | native **crashes** (exit 127), the interpreter reports `AX_UNSAFE_INTERP_UB` |

`two_vars.ax` (two separate variables) and `two_second_first.ax` are right.

Where to look: one hidden flag is made per captured variable (owner symbol with the top bit set), but it guards a member
place, so two member places share one flag. `drop_adopt_push` in `compiler/mir/drop.ax` also takes two places for the same
one when local, flag and *number* of projections agree; it never compares the projections, so the second is lost.

## Acceptance
- [ ] The programs above are tests in `tests/run/closure_refill` with the exact expected drops, interpreter and native.
- [ ] A matrix test: 1 to 3 members of one variable (fields, tuple elements, nested fields, different depths), a panic in
      each refill, in the first and in the second call; the drop log is compared with a list written by hand or by a model
      that is independent of the compiler.
- [ ] More than 8 projections (`drop_suffix_place` stops at 8) is right or refused.
- [ ] The converted refusals of T558o stay accepted; `unwind_no_refill_err` stays refused.
- [ ] Report `_workspaces/reports/T558x-report.md` with exact `## Files changed`.

## Out of scope
- `--panic unwind` on Linux. Editing `docs/` or `bootstrap/axiom0/`.

## Log
- 2027-01-01 created by the review of T558o
- 2026-12-31 23:04:36 started (attempt 1) T558x-impl
- 2027-01-01 00:21:38 accepted by QA -> done
