---
id: T588b
title: E14.6 — `impl Drop for` an enum is called
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T588]
priority: 11
status: done
attempts: 1
paths: [compiler/mir, compiler/own, compiler/types, tests/run/enum_drop, tests/ui/enum_drop]
spec: [spec/SPEC-12-drop.md, spec/SPEC-54-panic-unwinding.md]
covers: [REQ-OWNER-014]
started: 2026-12-29 16:54:15
finished: 2026-12-29 17:40:47
---
# T588b — E14.6 — `impl Drop for` an enum is called

## Goal
SPEC-12 AXS-DROP-008: `impl Drop for T` declares the destructor of `T`. For an `enum` `T` HEAD `df6737fc` accepts the impl and never calls it, without a diagnostic (T588 gate); only the payload is dropped. A lock, handle or memory block held by an enum is leaked in silence.

## Scope
- The destructor of an enum runs first, then the payload of the active variant, as a struct's destructor runs before its fields. Every way to a drop: end of scope, early exit, assignment (AXS-DROP-007), element of an array, field, payload of another enum, `Box`, `Vec`, generic enum, captured by a closure, async frame, `drop_in_place`, unwinding.
- Such an enum always needs drop, also when no variant has a payload that does; its `needs_drop` answer, `Copy` and `@derive(Copy)` checks are those of a struct with a destructor.
- Moving the payload out of such an enum by a pattern is refused as moving a field out of a struct with a destructor is: same code, help `match view(e)`.
- `Option`, `Result` and every enum without the impl keep their code byte for byte.

## Acceptance
- [ ] `tests/run/enum_drop` (interp, native, native-O1; exact stdout): each way of the Scope once, order destructor then payload, each value dropped once; one test with `--panic unwind`.
- [ ] `tests/ui/enum_drop`: payload moved out by `match`, `if let` and `let ... else`; `@derive(Copy)` with the impl.
- [ ] Mutation proof in the QA report: with the call removed the run tests fail.
- [ ] `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`; memgate PASS; the task gate passes with failing ids within `_workspaces/baseline-failures.txt` and `0 WEAK-NATIVE` for the new tests.
- [ ] Report `_workspaces/reports/T588b-report.md` with exact `## Files changed`.

## Out of scope
- `dyn` values (T568), `docs/`, `bootstrap/axiom0/`.

## Log
- 2026-12-28 created by architect (unblock-T559)
- 2026-12-29 16:54:15 started (attempt 1) T588b-impl
- 2026-12-29 17:40:47 accepted by QA -> done
