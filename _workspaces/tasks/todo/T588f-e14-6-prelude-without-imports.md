---
id: T588f
title: E14.6 — Common names need no `use`
phase: P14-comptime-2-0-reflection-genera
owner: axiom-frontend
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T588e]
priority: 22
status: todo
attempts: 0
paths: [compiler/resolve, compiler/driver, std/core/prelude.ax, tests/run/prelude, tests/ui/prelude]
locks: [spec/SPEC-02-grammar.md]
spec: [spec/SPEC-02-grammar.md, spec/SPEC-03-core-semantics.md]
covers: [REQ-OWNER-014]
---
# T588f — E14.6 — Common names need no `use`

## Goal
Found by `_workspaces/reports/ergonomics/run.py` on `main` `2830f5da`: 82 everyday snippets, 29 accepted. This task is for the rows `println_noimport`, `noimport_option`, `noimport_result`, `derive_noimport`, `read_file`, `args`.
A row is a wish, not a rule: where the snippet only has a wrong name or path, say so and correct the snippet.

## Scope
- SPEC-02 already names a prelude as the last step of name lookup, and `std/core/prelude.ax` exists, but nothing loads it for a program. Load it: `Option`, `Result`, `Some`, `None`, `Ok`, `Err`, `Vec`, `String`, `Box`, `print`, `println`, `assert`, `panic`, `drop` and the traits of `@derive`.
- A name of the program or of a `use` always wins, without a warning. An unused prelude name adds nothing to the build: no bytes, no measurable time.
- `use std.env` then `env.args()`: a `use` of a module makes its last name usable.
- `None` or `Ok` in a pattern is the variant, not a new binding; a misspelt variant in a pattern is an error.

## Acceptance
- [ ] `tests/run/prelude`, `tests/ui/prelude`: shadowing in each of the steps of name lookup, patterns, a package without std.
- [ ] `hello.exe` has the same size and build time as before (numbers in the report).
- [ ] The rows above are accepted by `run.py` with the right result, or the report gives the reason for each that is not. No row accepted before is refused.
- [ ] `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`; all of `run/`, `ui/`, `conformance/`; sources that axiom0 compiles keep the old spelling; report `_workspaces/reports/T588f-report.md` with exact `## Files changed`.

## Log
- 2027-01-02 created from the review of everyday code, at the request of the owner
