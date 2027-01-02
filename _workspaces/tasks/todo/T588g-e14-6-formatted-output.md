---
id: T588g
title: E14.6 — `println(f"n = {n}")` and `println(42)`
phase: P14-comptime-2-0-reflection-genera
owner: axiom-architect
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T588e]
priority: 23
status: todo
attempts: 0
paths: [spec/decisions, spec/INDEX.md, _workspaces/tasks/todo]
locks: [spec/SPEC-01-lexical.md, spec/SPEC-02-grammar.md, spec/ROADMAP.md]
spec: [spec/SPEC-01-lexical.md, spec/SPEC-02-grammar.md]
covers: [REQ-OWNER-014]
---
# T588g — E14.6 — `println(f"n = {n}")` and `println(42)`

## Goal
Found by `_workspaces/reports/ergonomics/run.py` on `main` `2830f5da`: 82 everyday snippets, 29 accepted. This task is for the rows `println_int`, `fstring`, `fstring_field`, `format_fn`.
A row is a wish, not a rule: where the snippet only has a wrong name or path, say so and correct the snippet.

## Scope
- SPEC-01 AXS-LEX-069 leaves interpolation open ("decide before E23.2") and no task holds the decision. Decide in an ADR: a prefixed literal `f"..."` with expressions in braces (calls, fields, nested quotes and braces), formats for width, alignment, precision and base (`{n:>8}`, `{name:<20}`, `{x:.2}`, `{n:#x}`), also with a width from a variable, `{{`. Width counts characters as shown, not bytes. Plain strings do not change.
- Checked when compiling: a type that cannot be shown is an error that says what to add. Writes straight to the output or buffer, without a `String` in between. `println` and `print` accept everything that can be shown.
- Then open the implementation tasks (lexer and parser, lowering, std) with priority 23 to 24. This task writes no compiler code.

## Acceptance
- [ ] ADR with `## Tóm tắt`, grammar, examples that are accepted and refused; implementation tasks on the board pass `taskctl lint`.
- [ ] The rows above are accepted by `run.py` with the right result, or the report gives the reason for each that is not. No row accepted before is refused.
- [ ] `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`; all of `run/`, `ui/`, `conformance/`; sources that axiom0 compiles keep the old spelling; report `_workspaces/reports/T588g-report.md` with exact `## Files changed`.

## Log
- 2027-01-02 created from the review of everyday code, at the request of the owner
- 2027-01-02 width and alignment added: the examples need 30 lines for one aligned row
