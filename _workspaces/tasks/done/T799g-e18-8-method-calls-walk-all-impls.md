---
id: T799g
title: E18.8 — Method calls do not walk all impls
phase: P18-compiler-architecture-2-0
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T799e, T558a]
priority: 11
status: done
attempts: 1
paths: [compiler/types/check/patterns.ax, compiler/types/check/calls.ax, compiler/types/check/items.ax, compiler/traits/solver.ax, compiler/traits/mono.ax, tests/perf/typeck_scaling, tests/perf/typeck_growth]
spec: [spec/SPEC-76-performance-contract.md]
covers: [REQ-OWNER-014]
started: 2026-12-25 09:28:14
finished: 2026-12-25 14:18:15
---
# T799g — E18.8 — Method calls do not walk all impls

## Goal
The cost of a method call does not depend on the number of `impl`s. Today `pre_find_method_types` (`compiler/types/check/patterns.ax`) resolves the self type of every `impl` for each call, and `find_method_in_scope` (`compiler/traits/solver.ax`)
walks all of them: with 1600 `impl`s, 18 of 24.5 s are type checking. The compiler has 26, so the self-build does not show it; large user programs do.

## Scope
- Resolve the self types once per state of the item list; find candidates by the head type of the receiver; blanket and generic `impl`s stay in a list that is always tried.
- Order of candidates, the ambiguity error and the preference for the concrete default-method instance stay as they are.


## Acceptance
- [ ] The compiled bundle is byte-identical with the compilers before and after the change (`-O0` and `-O1`); `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`; `check` gives the same output on every file of `tests/ui`.
- [ ] `compile_speed --workload scale`: typeck exponent from 2x to 4x at most 1.4 (1.95 before); typeck of 4x at least three times faster.
- [ ] `tests/perf/typeck_scaling`: growth guard with two program shapes (many path expressions, many `impl`s); fails on 08b5e34e for both. Merge it with the guard of T799e.
- [ ] A test with a specific, a generic and a blanket `impl` for the same method name, in both declaration orders: same choice or same ambiguity error as before.
- [ ] memgate PASS; task gate passes; report `_workspaces/reports/T799g-report.md` with exact `## Files changed`.

## Notes
- Evidence: `_workspaces/reports/T799-profile.md`, sections 3 and 10. Measure with `tools/bench/compile_speed` (T799), alternating runs. Owner, 2026-12-24: find the functions that still cost much and fix them.
- Trap: casts like `address_of(x.first_field) as *Struct` break when a field is added, because the compiler sorts struct fields.

## Log
- 2026-12-24 created by orchestrator (owner request)
- 2026-12-25 09:28:14 started (attempt 1) T799g-impl
- 2026-12-25 orchestrator: compiler/types/check/items.ax added (tc_method_impl_matches_receiver only)
- 2026-12-25 orchestrator: tests/perf/typeck_growth added, to be removed after its shape is in typeck_scaling (acceptance: merge the guards)
- 2026-12-25 orchestrator: compiler/typeck_traits/session.ax added (mono_seed_hir_items), items.ax also for tc_instantiate_default_methods
- 2026-12-25 orchestrator: session.ax not needed; compiler/traits/mono.ax added instead (mono_seed_hir_items only)
- 2026-12-25 14:18:15 accepted by QA -> done
