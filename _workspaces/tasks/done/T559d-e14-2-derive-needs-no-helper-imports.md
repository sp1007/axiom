---
id: T559d
title: E14.2 — `@derive` needs no import of helper types; `K.default()` works on enums
phase: P14-comptime-2-0-reflection-genera
owner: axiom-frontend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T559]
priority: 178
status: done
attempts: 1
paths: [compiler/syntax/derive.ax, compiler/resolve, compiler/hir/derive.ax, std/derive, tests/run/derive_imports, tests/ui/derive_imports, compiler/types/check/calls.ax]
spec: [spec/SPEC-61-reflection-derive.md]
covers: [REQ-OWNER-014]
started: 2026-12-30 19:58:53
finished: 2026-12-31 03:43:30
---
# T559d — E14.2 — `@derive` needs no import of helper types; `K.default()` works on enums

## Goal
The obvious spelling must work (REQ-OWNER-014). Found by the T559 gate:
```
use std.derive.Debug
@derive(Debug) struct S { a: i32 }        // AX_NAME_UNRESOLVED at `Debug`, no hint
```
The generated method names the type `BufWriter` (`DeriveReader` for `Deserialize`, `Hasher` for `Hash`) in the user's module, where it is not imported.
Hand-written code has a related limit: `K.default()` on an enum `K` that implements `Default` is `AX_NAME_UNRESOLVED`, while `(K).default()` works.

## Scope
- A name that only the generator wrote resolves to the item that the definition of the derived trait uses, whatever the user's module imports or declares. A user type named `BufWriter` in that module is neither used nor in conflict.
- Only the trait itself has to be in scope. If it is not, the error says which `use` line to add.
- `K.f()` with an enum `K`: a variant `f` first, then an associated function of an impl, as `(K).f()` finds it. An unknown name keeps today's error.

## Acceptance
- [ ] `tests/run/derive_imports` (interp, native, native-O1; exact stdout): `Debug`, `Hash`, `Serialize`, `Deserialize`, each with only the trait imported; the same with a user type of the helper's name; an alias import of the trait; `K.default()` on an enum, also one with a variant named `default`.
- [ ] `tests/ui/derive_imports`: trait not imported: the message contains the `use` line, and the program compiles with it.
- [ ] `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`; memgate PASS; the task gate passes with failing ids within `_workspaces/baseline-failures.txt` and `0 WEAK-NATIVE` for the new tests.
- [ ] Report `_workspaces/reports/T559d-report.md` with exact `## Files changed`.

## Out of scope
- New derivable traits, `docs/`, `bootstrap/axiom0/`.

## Log
- 2026-12-28 created by architect (unblock-T559)
- 2026-12-30 19:58:53 started (attempt 1) T559d-impl

- 2026-12-31 architect: paths extended calls.ax per QA FAIL; big2100 crash is regression to fix.
- 2026-12-31 03:43:30 accepted by QA -> done
