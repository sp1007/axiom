---
id: T588h
title: E14.6 — `s == "abc"` and `match s { "abc" => ... }`
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T588d]
priority: 22
status: todo
attempts: 0
paths: [compiler/types/check, compiler/syntax/parse, compiler/mir/lower, compiler/mir/builder.ax, tests/run/str_surface, tests/ui/str_surface]
locks: [spec/SPEC-02-grammar.md]
spec: [spec/SPEC-02-grammar.md, spec/SPEC-04-core-extensibility.md]
covers: [REQ-OWNER-014]
---
# T588h — E14.6 — `s == "abc"` and `match s { "abc" => ... }`

## Goal
Found by `_workspaces/reports/ergonomics/run.py` on `main` `2830f5da`: 82 everyday snippets, 29 accepted. This task is for the rows `str_eq`, `str_match`, `str_concat`.
A row is a wish, not a rule: where the snippet only has a wrong name or path, say so and correct the snippet.

## Scope
- `==`, `!=`, `<` between `str`, `String` and views of them, by bytes. String literals as patterns, also inside tuples and enum payloads and with `|`; `match` on a string needs `_`.
- `str + str`: decide. It allocates, so if it is refused the message says what to write.

## Acceptance
- [ ] `tests/run/str_surface`, `tests/ui/str_surface` (interp, native, native-O1): empty strings, same prefix, Vietnamese text, strings that differ only in the last byte.
- [ ] The rows above are accepted by `run.py` with the right result, or the report gives the reason for each that is not. No row accepted before is refused.
- [ ] `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`; all of `run/`, `ui/`, `conformance/`; sources that axiom0 compiles keep the old spelling; report `_workspaces/reports/T588h-report.md` with exact `## Files changed`.

## Log
- 2027-01-02 created from the review of everyday code, at the request of the owner
