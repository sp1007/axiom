---
id: T454b
title: Fix — several impls of one generic trait for the same Self are told apart (silent miscompile); integer `into()`/`try_into()`
phase: P12-numeric-floating-point-simd
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T454, T454a]
priority: 150
status: done
attempts: 1
paths: [tests/std/num/trait_dispatch_xfail.ax, tests/std/num/trait_dispatch_generic.ax, tests/std/num/trait_dispatch_ambiguous.ax, tests/std/num/into_xfail.test, tests/std/num/prog/into_xfail.ax]
locks: [compiler/traits/solver.ax, compiler/traits/mono.ax, compiler/types/typeck.ax, compiler/mir/builder.ax, tests/std/num/gen_tests.py, tests/std/num/gen_num.py, std/core/convert.ax, compiler/types/check]
spec: [spec/SPEC-03-core-semantics.md, spec/SPEC-40-integers.md, spec/decisions/ADR-0046-t423-fiber-followups-and-tracked-xfail.md]
covers: [REQ-SIMD-241, REQ-SIMD-242]
started: 2026-12-04 02:14:55
finished: 2026-12-04 18:23:24
---
# T454b — generic-trait dispatch with several impls for one Self

## Goal
`tests/std/num/trait_dispatch_xfail.ax` shows a **silent miscompile**: with `impl Conv<A> for S` and `impl Conv<B> for
S`, a call either reports `AX_TRAIT_AMBIGUOUS_METHOD` or, through a generic bound, silently uses the first impl
(prints `7 7` instead of `7 5007`). Because of it T454 shipped `From`/`TryFrom` as inherent generic methods and left
integer `into()`/`try_into()` out (`tests/std/num/into_xfail.test`). Both tests carry `xfail: T454`, a task that is
done (ADR-0046 D1 violation found at the P11 gate T311); this task owns them and removes the lines.

## Scope
- Trait solver / method resolution: select the impl by the trait's generic arguments (from the expected type, explicit
  turbofish, or the bound's arguments in generic code); report `AX_TRAIT_AMBIGUOUS_METHOD` only when the arguments are
  really undetermined. Monomorphization must key instances by the full trait reference (`Conv<A>` vs `Conv<B>`), not
  by trait + Self.
- Enable integer `into()`/`try_into()` in `std/core/convert.ax` (blanket `Into`/`TryInto` from `From`/`TryFrom` per
  SPEC-40), so `into_xfail.test` passes. Converting the inherent `from`/`try_from` of `std/core/num.ax` into trait impls
  is a separate follow-up if it exceeds one sitting; state it in the report.
- Remove the `xfail: T454` lines (and from `gen_tests.py` where it emits them).

## Acceptance
- [ ] `std/num/trait_dispatch_xfail.ax` and `std/num/into_xfail.test` PASS in all modes without `xfail:`; exact output.
- [ ] New tests: direct call, call through a generic bound, and an undetermined call (`AX_TRAIT_AMBIGUOUS_METHOD`
  compile-fail) for two impls of one generic trait on one type.
- [ ] `grep -rn "xfail: T454" tests std` is empty after T454a and this task. Selfhost groups `traits`,
  `typeck_traits`, `typeck` PASS.

## Out of scope
- `dyn` trait objects (P14).

## Notes
- Source: `_workspaces/reports/T454-qa.md` (F2 and follow-ups), `_workspaces/reports/T311-qa.md`.

## Log
- 2026-12-03 created by architect (T311 gate review; xfail naming a done task, ADR-0046 D1)
- 2026-12-04 02:14:55 started (attempt 1) 
- 2026-12-04 locks/paths widened by coordinator to include `compiler/mir/builder.ax` (trait-call resolution), `tests/std/num/gen_num.py` (generator for `std/core/convert.ax`), and `tests/std/num/trait_dispatch_{generic,ambiguous}.ax`
- 2026-12-04 18:23:24 accepted by QA -> done
