---
id: T558h
title: E14.2 — The bounds of a generic impl are checked where the impl is used
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: sonnet
depends: [T558a, T558b, T558e]
priority: 22
status: done
attempts: 1
paths: [compiler/traits, compiler/types/check, tests/run/impl_bounds, tests/ui/impl_bounds]
spec: [spec/SPEC-61-reflection-derive.md, spec/diagnostics.md]
covers: [REQ-OWNER-014]
started: 2027-01-02 14:59:52
finished: 2027-01-02 16:46:50
---
# T558h — E14.2 — The bounds of a generic impl are checked where the impl is used

## Goal
A program that `check` accepts must not fail in the linker. Reproduced 2026-12-23 with the T558b snapshot compiler:
```
use std.core.cmp.PartialEq
@derive(PartialEq)
struct W<T> { v: T }
struct N { v: i32 }
fn main() -> i32 {
    let x = W<N> { v: N { v: 1 } };
    let y = W<N> { v: N { v: 1 } };
    if x == y { 1 } else { 0 }        // check: ok; build: AX_LINK_UNDEFINED_SYMBOL: eq; run --interp: panic "unresolved function call"
}
```
The impl requires `T: PartialEq`, and `N` has none. `T = [3]i32` fails in the same way. An explicit bound (`fn e<T: PartialEq>`) is checked correctly today.

## Scope
- When an operator or a method call selects a generic impl (derived or written by hand), check the bounds of the impl for the type arguments, nested ones included (`W<W<N>>`). A failure is
  `AX_TRAIT_UNSATISFIED_BOUND` at the operator or call. It names the type, the missing trait and the impl that asks for it, and the help shows what to write: `@derive(PartialEq)` on `N` when `N` is a
  type of the package.
- The same check for the traits `PartialEq`, `Eq`, `PartialOrd`, `Ord`, `Hash`, `Clone`, `Default` and for user traits.
- `*x` where `x` already has a type error does not add a second, misleading `AX_TYPE_UNSUPPORTED_IN_BOOTSTRAP` (T558b-report.md round 2).

## Acceptance
- [ ] `tests/ui/impl_bounds`: the program above, `T = [3]i32`, a method call `x.eq(view(y))`, a nested instance, a hand-written generic impl with a `where` bound; one error each, at the use.
- [ ] `tests/run/impl_bounds` (interp, native, native-O1; exact stdout): the same programs with the bound satisfied; inside a generic function whose own bound provides the trait.
- [ ] No existing program of the suite is newly rejected, except those that failed to link; the report lists any such case.
- [ ] `FIXED-POINT (O1) OK`; task gate passes in `build-snap-T558h`, failing ids within `_workspaces/baseline-failures.txt`, `0 WEAK-NATIVE` for the new tests.
- [ ] Report `_workspaces/reports/T558h-report.md` with exact `## Files changed`.

## Out of scope
- Trait impls for arrays (T559c); conditional `Copy` (T558a); `bootstrap/axiom0/` (frozen), `docs/`.

## Log
- 2026-12-23 created by architect (unblock-T528a; T558b-report.md round 2, other findings)
- 2027-01-02 14:59:52 started (attempt 1) T558h-impl
- 2027-01-02 16:46:50 accepted by QA -> done
