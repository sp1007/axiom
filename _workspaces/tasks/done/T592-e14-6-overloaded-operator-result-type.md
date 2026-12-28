---
id: T592
title: E14.6 — The result of an overloaded operator has the instantiated type (leak and rejected valid programs with generic impls)
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T558a, T558b, T599]
priority: 12
status: done
attempts: 1
paths: [compiler/types/check, compiler/mir/builder.ax, compiler/mir/lower/rvalues.ax, tests/run/operator_generic, tests/ui/operator_generic]
spec: [spec/SPEC-04-core-extensibility.md, spec/SPEC-12-drop.md, spec/SPEC-03-core-semantics.md]
covers: []
started: 2026-12-28 06:08:15
finished: 2026-12-28 08:49:41
---
# T592 — E14.6 — The result of an overloaded operator has the instantiated type (leak and rejected valid programs with generic impls)

## Goal
`let c = a + b;` with `impl<X> Add for K<X>` never drops `c`, and `c.v` has the wrong type. Cause: `check_binary` (`compiler/types/check/coercion.ax`, the
`expr_methods` branch) returns `ret_type` of the method item as declared, without replacing the impl's parameters and `Self`.

Reproduced at HEAD `ca4bba63` (interp and native):
```
struct K<X> { v: X }
impl<X> Add for K<X> { fn add(self: Self, o: Self) -> Self { o } }
let c = a + b;          // a, b: K<R>, R: Drop -> one `drop`; `a.add(b)` gives two
let k: i32 = (d + e).v; // d, e: K<i32> -> AX_TYPE_MISMATCH
```
An impl for a concrete type (`impl Add for K`) is correct.

## Scope
- Use the path of an ordinary method call to instantiate the operator method: `Self`, impl parameters, associated types in the return type. Apply it to all
  operators that go through a trait, comparisons and compound assignment included.
- Type the right operand against the instantiated parameter type of the method. Record the type arguments for monomorphization and for T558a's bound check at operators.
- MIR (`mb_build_op_trait_binary`): the destination has the instantiated type.

## Acceptance
- [ ] `tests/run/operator_generic` (interp, native, native-O1; exact stdout with `drop` lines): `a + b`, a chain `a + b + c`, a discarded result, the operator inside a generic
  function, field access on the result, `==` and `<` on a generic type, each with the same output as the method-call form.
- [ ] `tests/ui/operator_generic`: `K<i32> + K<R>`, `K<i32> + i32`, and an operator whose impl needs `T: Copy` used with a type that is not `Copy`.
- [ ] `FIXED-POINT (O1) OK`; `memgate` PASS.
- [ ] Full task gate passes, failing ids within `_workspaces/baseline-failures.txt`, `0 WEAK-NATIVE` for the new tests.
- [ ] Report `_workspaces/reports/T592-report.md` with exact `## Files changed`.

## Out of scope
- New operator traits; operators on `view<T>` operands.

## Log
- 2026-12-22 created by architect (unblock-T558a, ADR-0067)
- 2026-12-24 architect (unblock-T558a cycle 2): depends += T599: the return type of an operator method can be `Self.Output`, which T599 makes a type of its own; this task then only applies the method-call path
- 2026-12-28 06:08:15 started (attempt 1) T592-impl
- 2026-12-28 08:49:41 accepted by QA -> done
