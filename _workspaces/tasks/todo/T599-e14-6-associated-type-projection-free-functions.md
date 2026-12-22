---
id: T599
title: E14.6 — `S.Item` in the signature of a free generic function
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T592]
priority: 165
status: todo
attempts: 0
paths: [compiler/resolve, compiler/types, compiler/traits, compiler/mir, tests/run/assoc_projection, tests/ui/assoc_projection]
spec: [spec/SPEC-02-grammar.md, spec/SPEC-04-core-extensibility.md]
covers: []
---
# T599 — E14.6 — `S.Item` in the signature of a free generic function

## Goal
SPEC-02 gives `T.Item` as the spelling of an associated type of a parameter. At HEAD `ca4bba63`:
```
trait Src { type Item; fn get(self: view<Self>) -> Self.Item; }
fn pull<S: Src>(s: view<S>) -> S.Item { s.get() }                       // AX_NAME_UNRESOLVED at `S.Item`
```
T558a also saw a generic call returning `I.Item` pass `check` and fail in `run` with `AX_VERIFY_CALL_SIGNATURE`, and an unresolved `T.Item` that has the number of the first type parameter.

## Scope
- Resolve `P.Item` for a type parameter `P` through its bounds and supertraits, in parameter types, return types, `where` clauses and bodies.
- Keep it as a projection until `P` is known and replace it at instantiation, so that it is never confused with a type parameter. Remove the conservative rule of T558a for bounds with
  associated types when this is done (`copy_req_*` in `compiler/own/unsafe.ax`: ask for a path extension, or report it as a follow-up).
- An ambiguous or missing associated type is a diagnostic at the path.

## Acceptance
- [ ] `tests/run/assoc_projection` (interp, native, native-O1; exact stdout): the program above, `Option<I.Item>`, a droppable `Item` dropped once, a nested call.
- [ ] `tests/ui/assoc_projection`: unknown name, two bounds with the same associated type, wrong use of the result type.
- [ ] Full task gate passes, failing ids within `_workspaces/baseline-failures.txt`, `0 WEAK-NATIVE` for the new tests.
- [ ] Report `_workspaces/reports/T599-report.md` with exact `## Files changed`.

## Log
- 2026-12-22 created by architect (unblock-T558a, ADR-0067)
