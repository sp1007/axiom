---
id: T559e
title: E14.2 — Derived `Debug`, `Default`, `Serialize`, `Deserialize` call the member through the trait; two derive messages say the real reason
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: sonnet
depends: [T559, T558e]
priority: 13
status: done
attempts: 1
paths: [compiler/syntax/derive.ax, compiler/hir/derive.ax, compiler/resolve, compiler/types/check, compiler/diag, std/derive, tests/run/derive_trait_method, tests/ui/derive_trait_method, compiler/types/derive_check.ax]
spec: [spec/SPEC-61-reflection-derive.md, spec/decisions/ADR-0069-method-lookup-visible-traits.md]
covers: [REQ-OWNER-014]
started: 2026-12-29 23:55:05
finished: 2026-12-30 00:27:49
---
# T559e — E14.2 — Derived members call the trait; two derive messages say the real reason

## Goal
SPEC-61 AXS-RFL-021 rule 5 (ADR-0069 D5): a derived operation on a member selects the method of the trait's impl. T558e did this for operators and
`PartialEq`; the bodies of `Debug`, `Default`, `Serialize` and `Deserialize` (T559) still use ordinary method lookup. Today a member type with an inherent
method named `default`, `serialize` or `debug_fmt` gives `AX_TRAIT_AMBIGUOUS_METHOD`, also when it implements two traits named `Default`. After T599e
(inherent methods first) the derive would silently call the inherent method, so this task comes first.

## Scope
- Extend the mechanism of T558e to every member call that the generators of `Debug`, `Default`, `Serialize` and `Deserialize` write (fields, variant
  payloads, the default variant, generic members). The trait is named by its identity, not by its name.
- `AX_DERIVE_UNSUPPORTED_ITEM` on a union, or `Default` / `Deserialize` on an enum without variants, has the headline "`@derive(Copy)` cannot be combined
  with `impl Drop`" (only the label is right). Each case gets its own headline; the Copy + Drop case keeps its text (T454c).
- A module whose own trait `Default` hides the std one: `@derive(Default)` implements the user's trait and the field check of `@derive(Deserialize)`, which
  finds derived traits by name, accepts the member. The program is refused with `AX_TRAIT_UNSATISFIED_BOUND` at the derive name; it must be
  `AX_DERIVE_FIELD_BOUND` at the field (SPEC-61 AXS-RFL-024, `spec/diagnostics.md`), with help. T559d does not cover this: it is about names that only the
  generator writes and imports of helper types.

## Acceptance
- [ ] `tests/run/derive_trait_method` (interp, native, native-O1; exact stdout): for each of the four derives a member type with an inherent method of the
      same name and another result; the derived code calls the trait method. A direct call `m.default()` / `m.serialize(..)` behaves as at HEAD.
- [ ] `tests/ui/derive_trait_method`: union, empty enum with `Default` and with `Deserialize`, Copy + Drop (unchanged), user trait `Default` over a member
      without it: code, headline and place.
- [ ] Generated output of the existing `tests/run/derive_std` programs is unchanged.
- [ ] `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`; memgate PASS; the task gate passes; report `_workspaces/reports/T559e-report.md` with exact `## Files changed`.

## Out of scope
- The lookup order itself (T599e), imports of helper types (T559d), impls for floats, arrays, tuples (T559b, T559c). `docs/`, `bootstrap/axiom0/`.

## Log
- 2026-12-28 created by axiom-architect (T559-qa.md round 3, follow-ups 1-3; T559-report.md follow-up 8)
- 2026-12-29 23:55:05 started (attempt 1) T559e-impl
- 2026-12-30 architect unblock: paths extended with derive_check.ax.
- 2026-12-30 00:27:49 accepted by QA -> done
