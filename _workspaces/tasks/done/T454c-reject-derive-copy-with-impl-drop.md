---
id: T454c
title: Fix — reject `@derive(Copy)` on a type with a lang `impl Drop` (AX_DERIVE_UNSUPPORTED_ITEM)
phase: P12-numeric-floating-point-simd
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: sonnet
depends: [T454a]
priority: 150
status: done
attempts: 1
paths: [tests/ui/copy_drop]
locks: [compiler/types/typeck.ax, compiler/types/types.ax, compiler/diag, compiler/types/check]
spec: [spec/SPEC-61-reflection-derive.md, spec/SPEC-12-drop.md, spec/SPEC-10-ownership.md, spec/diagnostics.md]
covers: [REQ-CORE-627]
started: 2026-12-05 07:31:31
finished: 2026-12-05 13:22:22
---
# T454c — `@derive(Copy)` + `impl Drop` is a compile error

## Goal
A struct or enum that carries `@derive(Copy)` and also has a language `impl Drop` (SPEC-12 AXS-DROP-008) is
accepted silently today (found by T454a). Copy and Drop exclude each other: a Copy value is duplicated bitwise and
never moved, so a destructor would run once per copy (double release of the resource). SPEC-61 AXS-RFL-021 and
`spec/diagnostics.md` already name the diagnostic: `AX_DERIVE_UNSUPPORTED_ITEM` ("illegal combination such as
`@derive(Copy)` on a `Drop` type"). This task implements only that combination now (soundness, P12); the rest of
`AX_DERIVE_UNSUPPORTED_ITEM` and the typed derive engine stay with T558.

## Scope
- Register `AX_DERIVE_UNSUPPORTED_ITEM` in the diagnostic code registry if it is not there yet (next to
  `AX_DERIVE_FIELD_BOUND`, `compiler/diag/ux2/mod.ax`, and in `compiler/diag/code.ax` / `explain` as the registry
  requires; keep numbering append-only).
- In typeck (after impls are collected), for every struct/enum whose `type_is_copy` comes from `@derive(Copy)`
  and that has a lang `impl Drop` (resolved per AXS-DROP-008; a user trait named `Drop` in another module does not
  count): report `AX_DERIVE_UNSUPPORTED_ITEM` at the `@derive(Copy)` attribute with a secondary label on the
  `impl Drop` header. Generic types: `impl<T> Drop for S<T>` with `@derive(Copy) struct S<T>` is also rejected.
- The interpreter, MIR and backends need no change (T454a already makes `impl Drop` win in drop elaboration).

## Acceptance
- [ ] `tests/ui/copy_drop/derive_copy_with_drop.ax` (ui): empty struct, struct with fields, generic struct and
  fieldless enum each with `@derive(Copy)` + `impl Drop`; one `//~ ERROR AX_DERIVE_UNSUPPORTED_ITEM` per type.
- [ ] `tests/ui/copy_drop/derive_copy_user_drop_trait_ok.ax` (run, interp + native): `@derive(Copy)` with an impl of
  a user trait named `Drop` declared in another module compiles and runs (AXS-DROP-008); exact `stdout:`.
- [ ] `tests/ui/copy_drop/drop_without_copy_ok.ax` (run): a non-Copy struct with `impl Drop` is unaffected; exact
  `stdout:` shows the destructor ran once.
- [ ] No existing test or std file is rejected (run `std/`, `run/drop`, `ui/drop`, `run/copy`, `std/num`);
  selfhost groups covering `typeck` PASS.

## Out of scope
- Other illegal derive combinations, `AX_DERIVE_FIELD_BOUND`, `AX_DERIVE_CONFLICT` (T558).
- axiom0 (frozen after T087).

## Notes
- Source: `_workspaces/reports/T454a-report.md` (Follow-ups), `_workspaces/reports/unblock-T454a.md`.

## Log
- 2026-12-03 created by architect (unblock-T454a follow-up)
- 2026-12-05 07:31:31 started (attempt 1) t454c-impl
- 2026-12-05 13:22:22 accepted by QA -> done
