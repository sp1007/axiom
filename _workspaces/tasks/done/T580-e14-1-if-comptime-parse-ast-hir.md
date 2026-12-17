---
id: T580
title: E14.1 — `if comptime cond` surface syntax in the parser, AST and HIR (SPEC-02 AXS-GRM-063a)
phase: P14-comptime-2-0-reflection-genera
owner: axiom-frontend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T551, T553]
priority: 177
status: done
attempts: 1
paths: [compiler/syntax/ast.ax, compiler/syntax/parse.ax, compiler/hir/hir.ax, compiler/hir/lower.ax, tests/parse/if_comptime, tests/hir/if_comptime, tests/ui/if_comptime, tests/run/if_comptime_surface.ax]
spec: [spec/SPEC-02-grammar.md, spec/SPEC-60-comptime-2-0.md, spec/decisions/ADR-0062-if-comptime-surface.md, tasks/0346]
covers: []
started: 2026-12-17 11:16:59
finished: 2026-12-17 14:23:43
---
# T580 — E14.1 — `if comptime cond` surface syntax in the parser, AST and HIR (SPEC-02 AXS-GRM-063a)

## Goal
The parser accepts `if comptime (cond) { … } else { … }` (SPEC-60 AXS-CTM-021 example) and carries a `comptime` flag from
the AST through HIR lowering, without changing behaviour yet: until T581 the branch is checked and lowered like an
ordinary `if`. Today the form gives `AX_PARSE_EXPECTED_TOKEN`.

## Scope
- Grammar per AXS-GRM-063a: after `if`, a `comptime` token is the marker unless the next token is `{` (then it stays the
  `comptime { … }` block condition); `if comptime let …` and `else if comptime …` are handled as specified (the else-if
  chain accepts the marker on each `if`; `let` after the marker is `AX_PARSE_EXPECTED_TOKEN` with a note).
- AST: `comptime` flag on the if node, printed by the AST dump (`if comptime` in the golden format); HIR: a flag on
  `HIR_EXPR_IF` copied in `lower.ax` and printed by the HIR dump; resolve and typeck ignore it for now.
- Keep `axiom0` parity out of scope (axiom0 is frozen); only the self-hosted parser changes. The compiler's own sources must
  not use the new form (the seed compiler of the fixed-point build must still parse them).

## Acceptance
- [ ] `tests/parse/if_comptime`: AST goldens for `if comptime (A == 0u32) { 1 } else { 2 }`, no-paren form, `else if comptime`,
  nested, and the unchanged `if comptime { true } { 1 } else { 2 }` (block condition) parse; negative `ui` tests for
  `if comptime let Some(x) = o { }` and `if comptime { }` with a missing block, each with the expected code and span.
- [ ] `tests/hir/if_comptime`: HIR dump shows the flag; plain `if` dumps are byte-identical to before (no regression in
  existing parse/hir goldens).
- [ ] Differential run test `tests/run/if_comptime_surface.ax` (interp, native, native-O1, exact stdout) proving the form behaves as an
  ordinary `if` until T581 (note: replaced by T581's tests there).
- [ ] Self-host fixed point (`build_axiomc.py --stage 3 --opt both`) holds; full test suite passes in the snapshot; report
  `_workspaces/reports/T580-report.md` with exact `## Files changed`.

## Out of scope
- Enforcing compile-time evaluability and eliding the branch (T581); formatter output (SPEC-101 task).
- Editing `docs/` or `bootstrap/axiom0/` (frozen at `axiom0-frozen`).

## Notes
- Phase P14. Follow-up 3 of `_workspaces/reports/T553-qa.md`; ADR-0062 D1/D2. Single-token lookahead only; the parser is
  newline-sensitive (AXS-GRM-010): `comptime` then a line break then the condition is allowed inside parentheses only.
- Canonical syntax (`axiom-syntax`): `=` binding, `.` paths.

## Log
- 2026-12-17 created by architect (T553 follow-up, ADR-0062)
- 2026-12-17 10:31:30 started (attempt 1) 
- 2026-12-17 10:46:50 requeue:  (not charged: attempt refunded)
- 2026-12-17 10:47:04 started (attempt 1) 
- 2026-12-17 11:13:10 requeue:  (not charged: attempt refunded)
- 2026-12-17 11:13:17 started (attempt 1) 
- 2026-12-17 11:16:57 requeue:  (not charged: attempt refunded)
- 2026-12-17 11:16:59 started (attempt 1) 
- 2026-12-17 14:23:43 accepted by QA -> done
