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
Found by `_workspaces/reports/ergonomics/run.py` on `main` `2830f5da`: 82 everyday snippets, 29 accepted. This task is for the rows `println_int`, `fstring`, `fstring_field`, `format_fn` and every `print_*` row.
A row is a wish, not a rule: where the snippet only has a wrong name or path, say so and correct the snippet.

## Scope
- SPEC-01 AXS-LEX-069 leaves interpolation open ("decide before E23.2") and no task holds the decision. Decide in an ADR: a prefixed literal `f"..."` with expressions in braces (calls, fields, nested quotes and braces), formats for width, alignment, precision and base (`{n:>8}`, `{name:<20}`, `{x:.2}`, `{n:#x}`), also with a width from a variable, `{{`. Width counts characters as shown, not bytes. Plain strings do not change.
- Everything can be printed, without an attribute and without a `use` (request of the owner): numbers, `bool`, `char`, strings, arrays, slices, tuples, `Option`, `Result`, `Vec`, `HashMap`, views and `Box` of them, every struct and enum of the program. `println(p)` gives `P { x: 1, y: 2 }`, `println(v)` gives `[1, 2, 3]`, `println(Some(3))` gives `Some(3)`. The compiler writes the code for a type when it is printed, and only then: a program that does not print it does not grow.
- `println(a, b, c)` prints the values with a space between them. The same rules in `print`, `eprintln`, `f"..."`, `to_string()`, `assert_eq` and `panic`.
- A type may say how it is shown to people (one method, one name); that one is used everywhere, also inside a list. Decide how strings look inside a structure (`["a", "b"]`), and a form on several lines for large values (`{x:#}`). `dbg(x)` prints file, line, the text of the expression and the value, and returns the value.
- Limits, to be decided in the ADR: `Secret` and what contains it prints `***`, never the value; a closure, a raw pointer or a handle prints its type (and address), not an error; very long lists and deep nesting are cut with a count only in `dbg` and panics, never in `println`; a value that refers to itself does not loop for ever. Printing lends the value, it never moves it.
- Writes straight to the output or buffer, without a `String` in between. In a generic function `println(x)` works for every `T` without a bound; if that is not possible, the message says which bound to write.
- Then open the implementation tasks (lexer and parser, lowering, std) with priority 23 to 24. This task writes no compiler code.

## Acceptance
- [ ] The ADR shows the exact output for each kind of value above, and measures the size that printing one struct adds.
- [ ] ADR with `## Tóm tắt`, grammar, examples that are accepted and refused; implementation tasks on the board pass `taskctl lint`.
- [ ] The rows above are accepted by `run.py` with the right result, or the report gives the reason for each that is not. No row accepted before is refused.
- [ ] `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`; all of `run/`, `ui/`, `conformance/`; sources that axiom0 compiles keep the old spelling; report `_workspaces/reports/T588g-report.md` with exact `## Files changed`.

## Log
- 2027-01-02 created from the review of everyday code, at the request of the owner
- 2027-01-02 width and alignment added: the examples need 30 lines for one aligned row
- 2027-01-02 every type can be printed, `println(a, b)`, `dbg`: request of the owner
