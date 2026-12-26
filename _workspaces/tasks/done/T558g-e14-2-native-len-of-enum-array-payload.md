---
id: T558g
title: E14.2 — Native `len(x)` of an array payload of an enum returns 0 inside a guard
phase: P14-comptime-2-0-reflection-genera
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T528a, T558b]
priority: 14
status: done
attempts: 1
paths: [compiler/lir/builder.ax, tests/run/enum_payload_len, tests/run/derive_bodies/guard_places.ax]
spec: [spec/SPEC-10-ownership.md, spec/SPEC-12-drop.md]
covers: []
started: 2026-12-26 17:42:30
finished: 2026-12-26 18:17:08
---
# T558g — E14.2 — Native `len(x)` of an array payload of an enum

## Goal
A native build returns the same length as the interpreter for every place `len` can be applied to. Today a native `len(x)`, with `x` an array payload bound by an enum
pattern and used in a match guard, is 0; the interpreter is right (T558b-report.md, round 1; also at HEAD). This is a silent wrong result.

## Cause (T558b engineer, to be confirmed)
The `MIR_RVALUE_LEN` branch in `compiler/lir/builder.ax` (about line 4514) does not follow enum variant fields when it computes the type of the place.

## Scope
- Compute the type of the place with the same function the other rvalues use, for every projection: variant field, struct and tuple field, index, dereference, and combinations of them.
- A projection that is not handled is a compile error, never length 0.
- `tests/run/derive_bodies/guard_places.ax` checks only the drops for `len`; let it check the value too.

## Acceptance
- [ ] `tests/run/enum_payload_len` (interp, native, native-O1; exact stdout): `len` of an array and of a slice payload in a guard and in an arm, nested enum, payload field of a struct,
  array element, through a `view`, two variants with arrays of different length.
- [ ] Mutation proof: without the fix the new test fails natively.
- [ ] `FIXED-POINT (O1) OK`; task gate passes, failing ids within `_workspaces/baseline-failures.txt`, `0 WEAK-NATIVE` for the new tests.
- [ ] Report `_workspaces/reports/T558g-report.md` with exact `## Files changed`.

## Out of scope
- Array lengths that are const parameters (T598). `bootstrap/axiom0/`, `docs/`.

## Log
- 2026-12-23 created by the orchestrator from T558b-report.md round 1
- 2026-12-26 17:42:30 started (attempt 1) T558g-impl
- 2026-12-26 18:17:08 accepted by QA -> done
