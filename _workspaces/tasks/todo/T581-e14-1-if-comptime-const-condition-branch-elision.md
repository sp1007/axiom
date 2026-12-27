---
id: T581
title: E14.1 — `if comptime` enforces a compile-time condition and elides the untaken branch from MIR
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T551, T553, T580, T558]
priority: 178
status: todo
attempts: 0
paths: [compiler/types/typeck.ax, compiler/types/check/exprs.ax, compiler/types/check/unsafe_check.ax, compiler/mir/builder.ax, compiler/mir/lower/control.ax, tests/ui/comptime/if_comptime, tests/mir/if_comptime, tests/run/if_comptime]
locks: [compiler/diag/code.ax]
spec: [spec/SPEC-02-grammar.md, spec/SPEC-60-comptime-2-0.md, spec/decisions/ADR-0062-if-comptime-surface.md, tasks/0346, tasks/0509]
covers: []
timeout_min: 240
started: 2026-12-27 09:59:41
---
# T581 — E14.1 — `if comptime` enforces a compile-time condition and elides the untaken branch from MIR

## Goal
Give the `if comptime (cond)` form (parsed by T580) its SPEC-60 AXS-CTM-020/021 meaning: the condition must be evaluable at
compile time (programmer-visible guarantee), and only the taken branch reaches MIR, in every specialised instance.

## Scope
- Typeck: the condition is `bool`; it is evaluated with the const evaluator (T552) with the `comptime` parameters / const
  generic arguments of the instance bound. Not evaluable -> `AX_CTM_NON_CONST_CAPTURE` (runtime local or parameter read) or
  `AX_CTM_RUNTIME_CALL_FORBIDDEN` (runtime call), with a fix-it note pointing at plain `if`. Evaluation failure inside the
  condition reports the evaluator's own code (`AX_CTM_PANIC`, `AX_CTM_STEP_LIMIT`).
- Both blocks are still parsed, resolved and type-checked once in the generic body (errors in the untaken block are
  reported); the value of the whole `if` has the type of the taken block, and a missing `else` yields `()` as for `if`.
- MIR builder: for each instance the untaken block is not lowered (no statements, no checks, no drop elaboration, no unwind
  edges); the taken block is lowered inline with all checked arithmetic, bounds checks and `Drop` semantics unchanged
  (`AXS-CTM-021`).
- Use existing diagnostic codes; if a new code is unavoidable, add it in `compiler/diag/code.ax` (locked) with a negative test.

## Acceptance
- [ ] Positive `tests/run/if_comptime`: the SPEC-60 `scale_value<comptime MODE: u32>` example for MODE = 0, 1, 3 (interp,
  native, native-O1; exact `stdout:`/`exit:`); an untaken branch containing `x / 0` and an overflowing product is accepted and
  never executed; a taken branch containing a trap still traps (exit 101, exact `panic:` text); nested `if comptime` and
  `else if comptime`; a `Drop` value live across the form is dropped once.
- [ ] `tests/mir/if_comptime`: structural golden of the dumped MIR (no `switchInt` for the condition, no blocks of the untaken
  branch); same program with a plain `if` keeps the `switchInt` at -O0.
- [ ] Negative `tests/ui/comptime/if_comptime`: runtime parameter / runtime local / runtime call in the condition, each with
  code, span and note; an error inside the untaken block is still reported.
- [ ] Mutation proof in the QA report: making the elision a no-op fails the MIR golden; removing the const check fails the
  negative test.
- [ ] Self-host fixed point (`build_axiomc.py --stage 3 --opt both`) holds; full test suite passes in the snapshot; report
  `_workspaces/reports/T581-report.md` with exact `## Files changed`.

## Out of scope
- Parser/AST/HIR flag (T580); formatter; `if comptime let` patterns (rejected by the grammar in v1).
- Editing `docs/` or `bootstrap/axiom0/` (frozen at `axiom0-frozen`).

## Notes
- Phase P14. ADR-0062 D1. `typeck.ax` and `mir/builder.ax` are large shared files: keep edits localised to the `HIR_EXPR_IF`
  handling; `locks:` files are not snapshotted, move `compiler/diag/code.ax` into `paths:` before `start` if a new code is needed.
- Canonical syntax (`axiom-syntax`): `=` binding, `.` paths.

## Log
- 2026-12-17 created by architect (T553 follow-up, ADR-0062)
- 2026-12-22 architect (unblock-T558 cycle 2, ADR-0066): depends += T558, whose uncommitted edits are in files this task also owns or locks
- 2026-12-27 09:59:41 started (attempt 1) T581-impl
- 2026-12-27 10:00:37 requeue: needs compiler/types/check/exprs.ax currently held by T558r (not charged: attempt refunded)
