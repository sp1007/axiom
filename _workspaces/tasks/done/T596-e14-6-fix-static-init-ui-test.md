---
id: T596
title: E14.6 — `non_const_init_err.ax` expects an error that SPEC-60 does not require
phase: P14-comptime-2-0-reflection-genera
owner: axiom-qa
reviewer: axiom-architect
model: sonnet
gate_model: sonnet
depends: [T583]
priority: 14
status: done
attempts: 1
paths: [tests/ui/static_items, tests/run/static_items, _workspaces/baseline-failures.txt]
spec: [spec/SPEC-60-comptime-2-0.md]
covers: []
started: 2026-12-23 07:13:47
finished: 2026-12-23 08:35:47
---
# T596 — E14.6 — `non_const_init_err.ax` expects an error that SPEC-60 does not require

## Goal
`tests/ui/static_items/non_const_init_err.ax` line 15 expects `AX_CONST_OVERFLOW` for `static BAD_FROM_STATIC: i32 = BASE_STATIC + 1;`. The compiler accepts it and is right: SPEC-60
AXS-CTM-032 orders `const` and `static` initialisers by their dependency graph, and `static C: i32 = B + 1; static B: i32 = 10;` gives 11 in interp and native. The test was written by T537 before that
rule and fails at HEAD `ca4bba63`.

## Scope
- Remove the wrong expectation and the wrong words in the header comment of that file. Keep the two runtime-call cases.
- Add a run test: an initialiser that reads an immutable `static` declared later, a chain of three, and a struct field of a `static`.
- Add ui cases: a cycle (`AX_CTM_CYCLE`), reading a `static mut` without `unsafe` (`AX_CONC_UNSYNC_STATIC`) and inside `unsafe` (`AX_CONST_OVERFLOW` today).
- Delete the line of this test in `_workspaces/baseline-failures.txt`.

## Acceptance
- [ ] `tests/ui/static_items` and `tests/run/static_items` pass (interp, native, native-O1; values pinned by hand).
- [ ] `grep non_const_init_err _workspaces/baseline-failures.txt` is empty.
- [ ] Report `_workspaces/reports/T596-report.md` with exact `## Files changed`.

## Out of scope
- Compiler changes. SPEC-60 names the code `AX_CTM_NON_CONST_STATIC_INIT` while the compiler reports `AX_CONST_OVERFLOW`; if a case above behaves differently from the spec, report it.

## Log
- 2026-12-22 created by architect (unblock-T558a, ADR-0067)
- 2026-12-23 07:13:47 started (attempt 1) T596-impl
- 2026-12-23 08:35:47 accepted by QA -> done
