---
id: T558a
title: E14.2 — `@derive(Copy)` on a generic type is Copy only when the stored members are (double drop in safe code)
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T558]
priority: 11
status: todo
attempts: 0
paths: [compiler/types/types.ax, compiler/own, compiler/mir/drop.ax, compiler/traits/solver.ax, std/core/iter/iter.ax, std/simd/matrix.ax, std/simd/tensor.ax, std/sync/atomic.ax, std/component/hot_reload/mod.ax, tests/ui/derive/qa_copy_generic_instance_move_err.ax, tests/ui/copy_generic, tests/run/copy_generic]
spec: [spec/SPEC-10-ownership.md, spec/SPEC-61-reflection-derive.md, spec/decisions/ADR-0066-derive-field-rule-conditional-copy-generation.md, spec/decisions/ADR-0044-t455-integer-model-gaps.md]
covers: [REQ-CORE-2177]
timeout_min: 300
---
# T558a — E14.2 — `@derive(Copy)` on a generic type is Copy only when the stored members are (double drop in safe code)

## Goal
Close a memory-safety hole: `type_is_copy` (`compiler/types/types.ax`) returns `true` for every instance of a generic
`@derive(Copy)` type, so `W<R>` with a `Drop` type `R` can be used twice and `R` is dropped twice in safe code (interp and
native). Rule: SPEC-10 AXS-OWN-003, ADR-0066 D2.

## Scope
- For a struct or enum instance with type arguments, `type_is_copy` also requires every resolved member (`fields`, or
  `variant_fields` for enums) to be `Copy`. `Str` members count as `Copy`. Non-generic types keep their result.
- Terminate on recursive types and stay linear on nested instances. `type_is_copy` is called on hot paths: cache the answer
  per type if needed (`AxType` has tail padding) and check `memgate` and the build time.
- Generic bodies: `W<T>` is `Copy` only when `T: Copy` is in scope or `T` is not stored by value. Find out where ownership of
  generic bodies is checked (before or after monomorphization) and make sure that no path copies a `W<T>` that is later
  instantiated with a non-Copy type. Record the finding in the report.
- Audit the generic `@derive(Copy)` types of std (`Range`, `RangeInclusive`, `Vec2`..`Vec4`, `Mat2`..`Mat4`, tensor and SoA views,
  `CasResult`, `HandleSlot`, `ComponentHandle`): add `T: Copy` bounds or stop copying where the body relied on the hole.
- Check that `needs_drop` in `compiler/mir/drop.ax`, the solver's `Copy` bound and `is_copy` in `compiler/own` agree with the
  new answer. `lb_type_is_copy_rec` (`compiler/lir/builder.ax`) appears only to choose between a physical copy and reuse for
  by-value arguments, where a too-wide answer costs a copy but is not unsafe. Confirm that, leave the file unchanged, and
  say so in the report.

## Acceptance
- [ ] The `xfail: T558a` line is removed from `tests/ui/derive/qa_copy_generic_instance_move_err.ax` and the test passes;
  `grep -rn "xfail: T558a" tests` is empty.
- [ ] `tests/run/copy_generic` (interp, native, native-O1; exact stdout): the QA program, changed to be valid, prints `drop` once
  per `R`; `W<i32>`, `W<[4]i32>`, `W<Str>`, `Handle<R> { raw: *const R }` and `Wrap<Wrap<i32>>` are still copied.
- [ ] `tests/ui/copy_generic`: use after move for a struct, tuple struct, enum payload, nested instance and two-parameter type; in a
  generic body `W<T>` used twice is an error without `T: Copy` and accepted with it; `need<T: Copy>` rejects `W<R>`.
- [ ] `FIXED-POINT (O1) OK`, `memgate` PASS, self-build time not visibly worse (at most 5 % on comparable runs); full task gate passes.
- [ ] Mutation proof in the QA report: restoring the early `return true` makes the new tests fail.
- [ ] Report `_workspaces/reports/T558a-report.md` with exact `## Files changed`.

## Out of scope
- Manual `impl Copy` semantics; the derive check itself (T558); derived bodies (T558b).
- Editing `docs/` or `bootstrap/axiom0/` (frozen at `axiom0-frozen`).

## Notes
- Existing user code that copied such a value now gets `AX_MOVE_USE_AFTER_MOVE`; that is intended (ADR-0066 Consequences).
- axiom0 keeps the old behaviour; the compiler sources must still compile with it.
- Generated bundles under `tests/std`, `tests/conformance` and `tests/perf` contain `CasResult<T>`; the harness regenerates them, never
  edit them. If a further file needs a bound, report it as a path gap instead of editing it.

## Log
- 2026-12-22 created by architect (unblock-T558 cycle 2)
