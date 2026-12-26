---
id: T558e
title: E14.2 — Derived bodies call the trait method, not an inherent method of the same name
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T558b]
priority: 13
status: done
attempts: 1
paths: [compiler/types/check, tests/run/derive_trait_method, tests/ui/derive_trait_method]
spec: [spec/SPEC-61-reflection-derive.md]
covers: []
started: 2026-12-27 05:47:43
finished: 2026-12-27 06:26:16
---
# T558e — E14.2 — Derived bodies call the trait method, not an inherent method of the same name

## Goal
A member type with an inherent `eq`, `cmp`, `hash` or `clone` next to its trait impl can be used in a derived type (SPEC-61 AXS-RFL-021 rule 5). Today:
```
use std.core.cmp.PartialEq
struct M { v: i32 }
impl M { fn eq(self: view<Self>, o: view<Self>) -> bool { self.v == o.v } }
impl PartialEq for M { fn eq(self: view<Self>, o: view<Self>) -> bool { self.v == o.v } }
@derive(PartialEq)
struct W { m: M }                 // AX_TRAIT_AMBIGUOUS_METHOD at the derive argument
```
Reproduced 2026-12-23 with the T558b snapshot compiler.

## Scope
- The member operation of `Clone`, `PartialEq`, `Ord` and `Hash` in a derived body selects the method of that trait's impl directly (`compiler/types/check/derive_ops.ax`). The same for the operators
  `==`, `!=`, `<`, `<=`, `>`, `>=`, `+` and the other operator traits.
- An ordinary call `m.eq(o)` with both candidates stays `AX_TRAIT_AMBIGUOUS_METHOD`.

## Acceptance
- [ ] `tests/run/derive_trait_method` (interp, native, native-O1; exact stdout): member types whose inherent `eq`, `cmp`, `hash` and `clone` print or return something different from the trait
      method; the derived operations and `==` on the member itself use the trait method. Also with a generic member type.
- [ ] `tests/ui/derive_trait_method`: the ordinary call is still ambiguous; a member with only the inherent method gives `AX_DERIVE_FIELD_BOUND`.
- [ ] `FIXED-POINT (O1) OK`; task gate passes in `build-snap-T558e`, failing ids within `_workspaces/baseline-failures.txt`, `0 WEAK-NATIVE` for the new tests.
- [ ] Report `_workspaces/reports/T558e-report.md` with exact `## Files changed`.

## Out of scope
- `bootstrap/axiom0/` (frozen), `docs/`.

## Log
- 2026-12-23 created by architect (T558b-qa follow-ups)
- 2026-12-25 architect (arch-findings-1225): priority 178 -> 13: T599e (method lookup, ADR-0069) needs it first. The test "the ordinary call is still ambiguous" is right until T599e changes the rule
- 2026-12-27 05:47:43 started (attempt 1) T558e-impl
- 2026-12-27 06:26:16 accepted by QA -> done
