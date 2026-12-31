---
id: T682a
title: E16 — `@cfg` on `match` arms, struct literal fields and tuple struct fields
phase: P16-targets-platforms
owner: axiom-frontend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T682]
priority: 98
status: done
attempts: 1
paths: [compiler/syntax, compiler/hir/cfg, compiler/fmt, tests/run/cfg_target, tests/ui/cfg]
spec: [spec/SPEC-88-cross-compilation-platform-layer.md, spec/SPEC-02-grammar.md]
covers: []
started: 2026-12-31 05:35:26
finished: 2026-12-31 06:50:18
---
# T682a — E16 — `@cfg` on `match` arms, struct literal fields and tuple struct fields

## Goal
SPEC-88 AXS-XCMP-016 lists the legal places of `@cfg`. Three of them are syntax errors today: a `match` arm, the initializer of a struct literal field, a field of a tuple struct.
A struct whose field is gated by `@cfg` therefore cannot be built with one literal.
Programs (Windows target): `_workspaces/reports/review-muse-2026-12-31/cfg_match_arm.ax`, `cfg_field_init.ax`, `cfg_tuple_field.ax`.

## Scope
- Parse the attribute at the three places, validate every predicate, prune before name resolution. `axiomc fmt` keeps the attribute.

## Acceptance
- [ ] The three programs, for `x86_64-windows` and `x86_64-linux`, in `tests/run/cfg_target`.
- [ ] `tests/ui/cfg`: a bad predicate at each place is `AX_NAME_INVALID_CFG_PREDICATE`; a `match` that is only exhaustive with a pruned arm is an error.
- [ ] `FIXED-POINT (O1) OK`; the task gate passes, failing ids within `_workspaces/baseline-failures.txt`, `0 WEAK-NATIVE` for the new tests.
- [ ] Report `_workspaces/reports/T682a-report.md` with exact `## Files changed`.

## Out of scope
- `docs/`, `bootstrap/axiom0/`.

## Log
- 2026-12-31 created by the review of branch `muse` (`_workspaces/reports/review-muse-2026-12-31.md`)
- 2026-12-31 05:35:26 started (attempt 1) T682a-impl
- 2026-12-31 06:50:18 accepted by QA -> done
