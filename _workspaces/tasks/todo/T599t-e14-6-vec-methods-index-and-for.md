---
id: T599t
title: E14.6 — `Vec` works as written: `v[i]`, `for x in v`
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T588d, T588a]
priority: 20
status: todo
attempts: 0
paths: [compiler/types/check, compiler/types/typeck.ax, compiler/own, compiler/mir/builder.ax, std/alloc/vec.ax, std/core/ops.ax, tests/run/vec_surface, tests/ui/vec_surface]
locks: [spec/SPEC-11-capability.md, spec/SPEC-03-core-semantics.md]
spec: [spec/SPEC-11-capability.md, spec/SPEC-03-core-semantics.md, spec/SPEC-62-generators.md]
covers: [REQ-OWNER-014]
---
# T599t — E14.6 — `Vec` works as written

## Goal
A list is used today as `vec_push(mut_view(v), x)` and `unsafe { *vec_get_ptr(view(v), i) }`. `v.push(x)` (`AX_TYPE_UNKNOWN_FIELD`), `v[i]` (`AX_TYPE_CANNOT_INDEX`) and
`for x in v` (`AX_TYPE_UNKNOWN_FIELD`) are refused. An application has to write `unsafe` to read a list. Found by T799j (section 9), left out of T599g, met again by the GUI sketches.

## Scope
- The methods are T588d. `v[n - 1]`, `v[v.len() - 1]` and `v[v.len() - 1] = x` work like for an array; a negative literal index is an error that says to write `v[v.len() - 1]`.
- `v[i]` and `v[i] = x`, `v[i].field = x`, `v[a..b]`: one way for a library type to offer an index, written in the spec first (a trait or the coercion to a slice; choose, give the reason). Same bounds check and same panic as for an array. Reading a `Copy` element copies it; moving an
  element that is not `Copy` out of `v[i]` is refused as for arrays.
- `for x in v` takes the elements out and drops the rest on `break`, `return` and unwinding; `for x in view(v)` and `for x in mut_view(v)` lend them. Changing `v` in the loop that lends it is refused.
- The message for a missing method or index names the type.

## Acceptance
- [ ] `tests/run/vec_surface` (interp, native, native-O1, exact stdout, with droppable elements and drop counts, zero-sized and over-aligned elements, `break` and a panic in the loop, index out of range): every point of the Scope. `_workspaces/reports/ui-direction/vec_wanted.ax` prints `434`.
- [ ] `tests/ui/vec_surface`: move out of `v[i]`, push while the list is lent, use after `for x in v`, a write through `view(v)`.
- [ ] A loop over `v[i]` at `-O1` is not slower than the `vec_get_ptr` form by more than the bounds check; numbers in the report.
- [ ] `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`; all of `run/`, `ui/`, `conformance/`; report `_workspaces/reports/T599t-report.md` with exact `## Files changed`.

## Out of scope
- Other collections (T900–T903 use what this task decides). `docs/`, `bootstrap/axiom0/`; sources that axiom0 compiles keep the old spelling.

## Log
- 2027-01-01 created from the GUI sketches (ADR-0071)
- 2027-01-02 methods moved to T588d, priority raised at the request of the owner; does not wait for T599s (a different rule)
