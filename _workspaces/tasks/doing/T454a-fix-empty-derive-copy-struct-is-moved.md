---
id: T454a
title: Fix — an empty struct marked `@derive(Copy)` is moved by its first use (AX_VERIFY_USE_AFTER_MOVE)
phase: P12-numeric-floating-point-simd
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: sonnet
depends: [T454]
priority: 150
status: doing
attempts: 1
paths: [tests/std/num/empty_copy_xfail.ax]
locks: [compiler/own, compiler/traits/solver.ax, compiler/types/typeck.ax, tests/std/num/gen_tests.py]
spec: [spec/SPEC-03-core-semantics.md, spec/SPEC-40-integers.md, spec/decisions/ADR-0046-t423-fiber-followups-and-tracked-xfail.md]
covers: [REQ-SIMD-211]
started: 2026-12-03 11:10:20
agent: T454a-impl
---
# T454a — empty `@derive(Copy)` struct is Copy

## Goal
`tests/std/num/empty_copy_xfail.ax` (written by T454) shows that a zero-field struct with `@derive(Copy)` is treated as
a move type: the second use reports `AX_VERIFY_USE_AFTER_MOVE`. A `Copy` type is never moved (SPEC-03). T454 worked
around it (`TryFromIntError` is not an empty Copy struct). The test's `// xfail: T454` names a task that is done,
which ADR-0046 D1 does not allow (found at the P11 gate T311); this task owns the repro and removes the line.

## Scope
- Find where Copy-ness is decided for an ADT with zero fields (derive expansion, trait solver `Copy` query, or the
  ownership pass's "is copy" predicate) and make an empty `@derive(Copy)` struct (and a fieldless `@derive(Copy)` enum,
  check it) Copy in typeck, own, verifier, interp and native.
- Remove `// xfail: T454` from `tests/std/num/empty_copy_xfail.ax` (rename the file to `empty_copy.ax` if it is not
  referenced by `gen_tests.py`; otherwise keep the name and update the generator only if it emits the xfail line).

## Acceptance
- [ ] `std/num/empty_copy_xfail.ax` (or its renamed successor) PASS in interp, native, native-O1 with no `xfail:` line;
  exact `stdout:` check.
- [ ] A new negative test: an empty struct **without** `@derive(Copy)` is still moved (`AX_VERIFY_USE_AFTER_MOVE`).
- [ ] `grep -rn "xfail: T454" tests std` does not list this file. Selfhost groups `own`, `traits`, `typeck` PASS.

## Out of scope
- Generic-trait dispatch (T454b).

## Notes
- Source: `_workspaces/reports/T454-qa.md` (F2, follow-ups), `_workspaces/reports/T311-qa.md`.

## Log
- 2026-12-03 created by architect (T311 gate review; xfail naming a done task, ADR-0046 D1)
- 2026-12-03 11:10:20 started (attempt 1) T454a-impl
