---
id: T559b
title: E14.2 — std.core: `Clone`, `PartialOrd` and `Default` for tuples
phase: P14-comptime-2-0-reflection-genera
owner: axiom-stdlib
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T559a, T589]
priority: 180
status: done
attempts: 1
paths: [std/core, tests/std/core_impls]
spec: [spec/SPEC-61-reflection-derive.md, spec/SPEC-11-capability.md]
covers: []
started: 2026-12-31 14:24:33
finished: 2026-12-31 19:09:10
---
# T559b — E14.2 — std.core: `Clone`, `PartialOrd` and `Default` for tuples

## Goal
Tuples up to arity 4 have the traits that their elements have, as they already do for `PartialEq`, `Eq`, `Ord` and `Hash`, so that `T: Clone`, `T: PartialOrd` and `T: Default` accept a tuple.

## Scope
- `impl<A: Clone, B: Clone> Clone for (A, B)` and so on, arity 2 to 4, for `Clone`, `PartialOrd` (lexicographic; the first result that is not `Equal`, `Option.None` included, is returned) and `Default`.
- No body moves an element out of a view (AXS-CAP-012; T589 fixes the existing tuple impls).

## Acceptance
- [ ] `tests/std/core_impls` (interp, native, native-O1; exact stdout): each trait and arity through a generic function; `(1.0, NaN)` compared with `(1.0, 2.0)` gives `None` and with `(2.0, NaN)`
      gives `Less`; `Clone` of `(i32, D)` with a droppable `D` drops the original and the copy once each.
- [ ] `FIXED-POINT (O1) OK`; task gate passes in `build-snap-T559b`, failing ids within `_workspaces/baseline-failures.txt`, `0 WEAK-NATIVE` for the new tests.
- [ ] Report `_workspaces/reports/T559b-report.md` with exact `## Files changed`.

## Out of scope
- `bootstrap/axiom0/` (frozen), `docs/`.

## Log
- 2026-12-23 created by architect (T559a follow-ups)
- 2026-12-31 14:24:33 started (attempt 1) T559b-impl
- 2026-12-31 19:09:10 accepted by QA -> done
