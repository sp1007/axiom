---
id: T597
title: E14.6 — Tuple-struct patterns `S(a, b)`
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T558b, T588]
priority: 178
status: todo
attempts: 0
paths: [compiler/types/check, compiler/types/exhaust.ax, compiler/mir/builder.ax, tests/run/tuple_struct_pat, tests/ui/tuple_struct_pat]
spec: [spec/SPEC-02-grammar.md, spec/SPEC-11-capability.md]
covers: []
---
# T597 — E14.6 — Tuple-struct patterns `S(a, b)`

## Goal
SPEC-02 AXS-GRM-095 lists tuple-struct patterns (`UserId(n)`). The parser accepts them, the type checker rejects them (T558b report, follow-ups).

## Scope
- `S(a, b)`, nested patterns, `_`, literals and `..`-free arity check in `let`, `match`, `if let`, `while let` and `let ... else`, for generic and imported tuple structs.
- By value: a partial move of the bound members, rejected when `S` has its own `Drop` (SPEC-10 AXS-OWN-005). On a view scrutinee: AXS-CAP-012 rule 4 (T588).
- The visibility rule of members is the one of struct patterns. A single such pattern with irrefutable members is irrefutable.

## Acceptance
- [ ] `tests/run/tuple_struct_pat` (interp, native, native-O1; exact stdout) with members of different sizes and a droppable member dropped once.
- [ ] `tests/ui/tuple_struct_pat`: wrong member count, wrong type, private member, non-exhaustive literal, partial move out of a type with `Drop`.
- [ ] Full task gate passes, failing ids within `_workspaces/baseline-failures.txt`, `0 WEAK-NATIVE` for the new tests.
- [ ] Report `_workspaces/reports/T597-report.md` with exact `## Files changed`.

## Log
- 2026-12-22 created by architect (unblock-T558a, ADR-0067)
