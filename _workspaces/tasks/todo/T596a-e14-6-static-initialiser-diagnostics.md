---
id: T596a
title: E14.6 — A non-constant `static` initialiser gets its own error, and a cycle gets one error
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T596, T558a, T558b]
priority: 150
status: todo
attempts: 0
paths: [compiler/types, compiler/interp, compiler/interp_opt, compiler/diag, tests/ui/static_items, tests/ui/comptime]
spec: [spec/SPEC-60-comptime-2-0.md, spec/diagnostics.md]
covers: []
---
# T596a — E14.6 — Diagnostics for `static` initialisers

## Goal
The error says what is wrong. Today a runtime call in a `static` initialiser, and a read of a `static mut` inside `unsafe`, are reported as `AX_CONST_OVERFLOW` although nothing
overflows. SPEC-60 AXS-CTM-032 names `AX_CTM_NON_CONST_STATIC_INIT`; the code is declared but nothing emits it (T596-report.md).

## Scope
- Emit `AX_CTM_NON_CONST_STATIC_INIT` for `const`, `static` and `@thread_local static` initialisers that need run-time evaluation. The message points at the call or read that is not
  constant and says what to do instead (REQ-OWNER-014). A real overflow keeps `AX_CONST_OVERFLOW`.
- A cycle of initialisers is reported once as `AX_CTM_CYCLE`, without follow-on errors on its members.
- Update the expectations in `tests/ui/static_items` that pin the old codes (`non_const_init_err.ax`, `init_reads_static_mut_unsafe_err.ax`, `init_cycle_err.ax`).

## Acceptance
- [ ] ui tests: runtime call, nested call, `static mut` read in `unsafe`, a real overflow, cycles of one, two and three items; one error each at the right span.
- [ ] `check`, `build` and `run` report the same codes.
- [ ] Full task gate passes, failing ids within `_workspaces/baseline-failures.txt`.
- [ ] Report `_workspaces/reports/T596a-report.md` with exact `## Files changed`.

## Notes
- If the code that evaluates initialisers is outside `paths:`, ask the orchestrator to extend them.

## Log
- 2026-12-23 created by the orchestrator from T596-report.md
