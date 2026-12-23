---
id: T559c
title: E14.2 — Arrays have the traits of their elements (`PartialEq`, `Eq`, `PartialOrd`, `Ord`, `Hash`, `Clone`, `Default`)
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T598, T559b, T558h]
priority: 181
status: todo
attempts: 0
paths: [compiler/traits, compiler/types, std/core, tests/std/core_impls, tests/run/array_traits, tests/ui/array_traits, tests/ui/impl_bounds]
spec: [spec/SPEC-61-reflection-derive.md, spec/SPEC-11-capability.md]
covers: [REQ-OWNER-014]
---
# T559c — E14.2 — Arrays have the traits of their elements

## Goal
`[1, 2, 3] == [1, 2, 3]`, `W<[3]i32>` with a derived `PartialEq`, and `e<T: PartialEq>` called with an array work. Today (T558b snapshot compiler, 2026-12-23): `==` on arrays is `AX_TYPE_OPERATOR`,
the bound is `AX_TRAIT_UNSATISFIED_BOUND`, and `impl<T: PartialEq, const N: usize> PartialEq for [N]T` is accepted but never selected. A derived type with an array member already works,
because the generator of T558b handles that member itself.

## Scope
- The trait solver selects an impl for `[N]T` and binds `T` and `N` (needs the const parameters of T598).
- `std/core`: impls for `[N]T` of `PartialEq`, `Eq`, `PartialOrd` and `Ord` (lexicographic), `Hash`, `Clone` and `Default`, each with the same bound on `T`. No body moves an element out of a view.
- The array case of the derive generator stays if its results are the same as those of the std impls; the test compares them.

## Acceptance
- [ ] `tests/run/array_traits` (interp, native, native-O1; exact stdout): each trait through an operator or method, a generic function and a derived `W<[N]T>`; `N` = 0, 1, 3; nested arrays; two lengths in
      one program; `Clone` of an array with a droppable element drops the original and the copy once each.
- [ ] `tests/ui/array_traits`: an element type without the trait is `AX_TRAIT_UNSATISFIED_BOUND`; arrays of different length are a type error. The `[3]i32` case of `tests/ui/impl_bounds` moves to the run tests.
- [ ] `FIXED-POINT (O1) OK`; task gate passes in `build-snap-T559c`, failing ids within `_workspaces/baseline-failures.txt`, `0 WEAK-NATIVE` for the new tests.
- [ ] Report `_workspaces/reports/T559c-report.md` with exact `## Files changed`.

## Out of scope
- Slices, raw pointers, `Debug` and `Serialize`; `bootstrap/axiom0/` (frozen), `docs/`.

## Log
- 2026-12-23 created by architect (unblock-T528a; T558b-report.md round 2, other findings)
