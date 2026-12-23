---
id: T594
title: E14.6 — Extend the move-out and `[e; N]` rules to every type that is not `Copy`
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T590, T593, T558c]
priority: 190
status: todo
attempts: 0
paths: [compiler, std, tests/run/strict_non_copy, tests/ui/strict_non_copy]
spec: [spec/SPEC-11-capability.md, spec/SPEC-10-ownership.md, spec/decisions/ADR-0067-move-out-of-views.md]
covers: [REQ-CAP-024]
timeout_min: 300
---
# T594 — E14.6 — Extend the move-out and `[e; N]` rules to every type that is not `Copy`

## Goal
T589, T590 and T593 enforce AXS-CAP-012 and AXS-OWN-008 for owner-like types only. A struct without destructor and without `@derive(Copy)` can still be duplicated through a
view (`struct P { x: i32 }`, `let a = *p`) or with `[p; 3]`. This task removes the exception, so the rules hold for every type that is not `Copy`.

## Scope
- First make the check report and count all sites in `compiler/` and `std/`; put the numbers in the report. If more than about 150 sites or 40 files need an edit, do std in this
  task and report the rest for a split.
- Migrate: `@derive(Copy)` on plain data, otherwise a view, `clone()` or a restructured body. Every added `@derive(Copy)` on a public std type is listed.
- Replace the predicate "owner-like" by "not `Copy`" in the three checks.

## Acceptance
- [ ] `tests/ui/strict_non_copy`: `*p`, `p.f`, `s[i]`, a by-value use of a pattern binding and `[e; 2]` with a plain struct are rejected (a `match p.r` that only reads its bindings stays valid); `tests/run/strict_non_copy`: the migrated forms work in all modes.
- [ ] No use of the "owner-like" predicate is left in these checks.
- [ ] `FIXED-POINT (O1) OK`; `memgate` PASS.
- [ ] Full task gate passes, failing ids within `_workspaces/baseline-failures.txt`, `0 WEAK-NATIVE` for the new tests.
- [ ] Report `_workspaces/reports/T594-report.md` with exact `## Files changed`.

## Out of scope
- `bootstrap/axiom0/`. The sources must still compile with it.

## Log
- 2026-12-22 created by architect (unblock-T558a, ADR-0067)
