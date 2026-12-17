---
id: T582
title: E14.1 — Formatter prints the `if comptime` marker and the AST-equivalence verifier checks it
phase: P14-comptime-2-0-reflection-genera
owner: axiom-frontend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T580]
priority: 177
status: done
attempts: 1
paths: [compiler/fmt/printer, compiler/fmt/verify, tests/fmt/if_comptime, tools/affected_map.txt, tests/smoke.list]
locks: []
spec: [spec/SPEC-02-grammar.md, spec/decisions/ADR-0062-if-comptime-surface.md, tasks/0346]
covers: []
started: 2026-12-17 14:27:13
finished: 2026-12-17 21:08:09
---
# T582 — E14.1 — Formatter prints the `if comptime` marker and the AST-equivalence verifier checks it

## Goal
`axiomc fmt` must round-trip the `if comptime` form (SPEC-02 AXS-GRM-063a, parsed by T580). Today
`compiler/fmt/printer` and `compiler/fmt/verify` ignore `AstExpr.is_comptime_if`, so formatting a marked
`if` silently drops `comptime` (changing the meaning once T581 lands) and the verifier cannot notice.
Found by the T580 QA gate (F1); ADR-0062 Consequences name the formatter as affected.

## Scope
- `compiler/fmt/printer/mod.ax` (`EXPR_IF` printing, including the `else if` chain recursion at the
  `eb_k == EXPR_IF` branch): print `if comptime <cond> { .. }` for a marked node and `else if comptime <cond>`
  for a marked node in an else position; unmarked nodes print byte-identically to today. Keep the condition
  spelling the author wrote (parenthesised or not); the marker and condition stay on the `if` line.
- Block-condition form `if comptime { true } { 1 } else { 2 }` is an UNMARKED `if` whose condition is a
  `comptime { .. }` block: it must keep printing as today and must not gain or lose a marker.
- `compiler/fmt/verify/mod.ax` (`EXPR_IF` comparison): the AST-equivalence check compares `is_comptime_if`
  of the two nodes; a dropped, added or moved marker is reported like any other structural difference.
- Tests in `tests/fmt/if_comptime` (same `.test`/oracle style as `tests/run/fmt_engine`; one `.test` file may drive
  several `.ax` inputs): exact expected formatter output; idempotence (format twice = once).
- If `tests/fmt` is not mapped yet, add the line for `compiler/fmt` -> `tests/fmt` to `tools/affected_map.txt`
  (locked file: move it to `paths:` before `start`, locks are not snapshotted).

## Acceptance
- [ ] A marked `if` round-trips through the formatter with `comptime` kept: paren form, no-paren form,
  `else if comptime` chains (marked, marked, plain `else`), marked inside the then- and the else-branch of another
  marked `if`, and a marked `if` used as an expression value; each case has a golden with the exact output.
- [ ] Unmarked `if`, `if let`, `else if` and the block-condition `if comptime { .. } { .. }` form are byte-identical
  to the pre-change output (existing `tests/run/fmt_engine`, `tests/run/fmt_cli`, `tests/conformance/p19/e19_2_formatter`
  still pass unchanged).
- [ ] The verifier detects a dropped marker: a test (using the verify entry point on two ASTs / sources that differ only
  in `comptime`) must report a difference, and a mutation proof in the report (printer made to drop `comptime`) must make
  the round-trip tests FAIL via the verifier, not only via the golden compare.
- [ ] `tests/fmt/if_comptime` tests have exact `stdout:` expectations (no exit-0-only checks); self-host fixed point
  (`build_axiomc.py --stage 3 --opt both`) holds; full task gate passes in the snapshot; report
  `_workspaces/reports/T582-report.md` with exact `## Files changed`.

## Out of scope
- Parser/AST/HIR (T580), const-condition enforcement and branch elision (T581); new diagnostics.
- Editing `docs/` or `bootstrap/axiom0/` (frozen at `axiom0-frozen`).

## Notes
- Phase P14. Not on the critical path of T581 or T555; it is a P14 gate input (T314) so that no released formatter
  can rewrite `if comptime` into plain `if` before the P14 exit.
- The compiler's own sources must not use the new form (seed-compiler rule of ADR-0062); test inputs are `.ax` data
  read by the formatter, not compiled into the compiler.
- Line breaks after `comptime`: no special rule (ADR-0062 D1a); the printer never emits a newline between `comptime`
  and the condition.
- Canonical syntax (`axiom-syntax`): `=` binding, `.` paths.

## Log
- 2026-12-17 created by architect from T580 QA follow-up F1 (no open task owned compiler/fmt for the marker)
- 2026-12-17 14:27:13 started (attempt 1) 
- 2026-12-17 21:08:09 accepted by QA -> done
