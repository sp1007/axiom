---
id: T599c
title: E14.6 — `S.Item` can be written in the signature and body of a free generic function
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T599]
priority: 12
status: done
attempts: 1
paths: [compiler/resolve, compiler/types, compiler/traits, tests/run/assoc_signature, tests/ui/assoc_signature]
spec: [spec/SPEC-02-grammar.md, spec/SPEC-04-core-extensibility.md]
covers: [REQ-OWNER-014]
timeout_min: 240
started: 2026-12-29 22:35:48
finished: 2026-12-29 22:58:00
---
# T599c — E14.6 — `S.Item` can be written in the signature and body of a free generic function

## Goal
SPEC-02 gives `T.Item` as the spelling of an associated type of a parameter. At HEAD `ca4bba63`:
```
trait Src { type Item; fn get(self: view<Self>) -> Self.Item; }
fn pull<S: Src>(s: view<S>) -> S.Item { s.get() }                       // AX_NAME_UNRESOLVED at `S.Item`
```
T599 makes the types right; since then `-> S` for this function is a type error, and `S.Item` is the only correct spelling.

## Scope
- Resolve `P.Item` for a type parameter `P` through its bounds and supertraits, in parameter types, return types, `where` clauses (`where S.Item: Copy`) and bodies. Reuse the projection of T599.
- `Self.Item` in a trait whose supertrait declares `Item` resolves too (`AX_NAME_UNRESOLVED` at HEAD, T558a report round 2; reproduced 2026-12-25).
- An ambiguous or missing associated type is a diagnostic at the path; for an ambiguous one it names the traits and says what to write.

## Acceptance
- [ ] `tests/run/assoc_signature` (interp, native, native-O1; exact stdout): the program above, `Option<I.Item>`, a droppable `Item` dropped once, a nested call, `where S.Item: Copy` used twice.
- [ ] `tests/ui/assoc_signature`: unknown name, two bounds with the same associated type, wrong use of the result type, `S.Item` used twice without a `Copy` bound.
- [ ] `FIXED-POINT (O1) OK`; the task gate passes; report `_workspaces/reports/T599c-report.md` with exact `## Files changed`.

## Out of scope
- New syntax (`<S as Src>.Item`): if an ambiguity cannot be written at all, report it. `docs/`, `bootstrap/axiom0/`.

## Log
- 2026-12-24 created by architect (unblock-T558a cycle 2; split from T599)
- 2026-12-29 22:35:48 started (attempt 1) T599c-impl
- 2026-12-29 22:58:00 accepted by QA -> done
