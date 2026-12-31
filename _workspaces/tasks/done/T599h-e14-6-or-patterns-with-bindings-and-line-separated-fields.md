---
id: T599h
title: E14.6 — Or-patterns may bind names; struct fields may be separated by line breaks
phase: P14-comptime-2-0-reflection-genera
owner: axiom-frontend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T588, T558n]
priority: 16
status: done
attempts: 1
paths: [compiler/resolve, compiler/syntax, compiler/hir/lower.ax, compiler/types/check, compiler/types/exhaust.ax, compiler/mir/builder.ax, compiler/fmt, tests/run/or_pattern_bind, tests/ui/or_pattern_bind, tests/parse/line_separated]
spec: [spec/SPEC-02-grammar.md]
covers: [REQ-OWNER-014, REQ-PAT-038, REQ-PAT-039]
started: 2026-12-31 11:57:08
finished: 2026-12-31 14:41:14
---
# T599h — E14.6 — Or-patterns may bind names; struct fields may be separated by line breaks

## Goal
Two rules of the grammar that the compiler does not follow (reproduced 2026-12-25):
- `match e { E.A(x) | E.B(x) => x, E.C => 0 }` is `AX_NAME_DUPLICATE_BINDING` (`resolve_pat_inner`). Every or-pattern with a name is refused.
- `struct S {` newline `a: i32` newline `b: i32` newline `}` is `AX_PARSE_EXPECTED_ITEM`, although AXS-GRM-016 allows a line break as separator in every `{ }` list.

## Scope
- All alternatives bind the same names with the same types; each name is one variable. A name that is missing in an alternative, or has another type there, is an error that names the alternative and the name.
- In `match` (with and without a guard), `if let`, `while let`, nested (`(E.A(r) | E.B(r), 1)`), payloads that are moved, copied and read through a view (T588). The parts of the matched value that no name takes are dropped once. The MIR builder has code for choices
  (`mb_lookup_or_choice`) that nothing could reach until now: expect faults there.
- Separators: struct fields, enum variants, struct literals, struct patterns, `use` groups; the formatter keeps its canonical form, a comment between two fields stays in place.

## Acceptance
- [ ] `tests/run/or_pattern_bind` (interp, native, native-O1; exact stdout with drop counts): the forms of the Scope, 2 and 20 alternatives, 1 and 20 names.
- [ ] `tests/ui/or_pattern_bind`: missing name, other type, a real duplicate inside one alternative, exhaustiveness with or-patterns.
- [ ] `tests/parse/line_separated`: each list with commas, line breaks, both mixed, and a comma at the start of a line.
- [ ] `FIXED-POINT (O1) OK`; the task gate passes; report `_workspaces/reports/T599h-report.md` with exact `## Files changed`.

## Out of scope
- Tuple-struct patterns (T597). `docs/`, `bootstrap/axiom0/`; sources that axiom0 compiles keep the old spelling.

## Notes
- Programs: `_workspaces/parked/arch-findings-1225/orpat.ax`, `_workspaces/parked/T558i-findings/small_or.ax`.

## Log
- 2026-12-25 created by architect (arch-findings-1225; found by the check of T558i and by T799)
- 2026-12-31 11:57:08 started (attempt 1) T599h-impl
- 2026-12-31 14:41:14 accepted by QA -> done
