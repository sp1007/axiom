---
id: T588c
title: E14.6 — Correct programs refused: a view through a temporary view, `p[1..3][i]`, `loop {}` as a field value
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T588a, T571]
priority: 16
status: todo
attempts: 0
paths: [compiler/own, compiler/mir, compiler/types/check, tests/run/view_of_temporary, tests/ui/view_of_temporary, tests/ui/array_move]
spec: [spec/SPEC-11-capability.md, spec/SPEC-03-core-semantics.md]
covers: [REQ-OWNER-014]
---
# T588c — E14.6 — Correct programs refused: a view through a temporary view, `p[1..3][i]`, `loop {}` as a field value

## Goal
Programs that should compile (T588 and T559 gates; the same at HEAD `df6737fc`):
| Program | Today |
|---|---|
| `let v = match view(p.o) { Option.Some(q) => q, Option.None => view(p.r) }` with `p: view<K>` | `AX_CAP_OUTLIVES_OWNER`; `let t = view(p.o); match t { .. }` works |
| `p[1..3][i]` on a slice | interp panics "indexing into non-array/slice"; native ends with `AX_ICE_INTERNAL` |
| `S { a: loop {} }` | `AX_VERIFY_TYPE_MISMATCH` from the MIR verifier |

## Scope
- AXS-CAP-010: a view made through a temporary view has the root of the place that the temporary views, not the temporary. Cover field, index, method call and nested temporaries. A view of a temporary *value* stays `AX_CAP_OUTLIVES_OWNER`.
- Indexing the result of a range index, read and write, on `view<[T]>`, `mut_view<[T]>` and arrays, with the bounds checks of both steps.
- An expression of type `never` as field value, tuple or array element, argument and payload.
- `AX_MOVE_OUT_OF_PLACE` for an element says "bind `q` without `mut`" only when `q` is `mut`.

## Acceptance
- [ ] N1 (T588-qa.md round 2): `let Option.Some(q) = w(p).v.r else {..}`, where the root owns a droppable value and the payload is drop-free but not
      `Copy`, is accepted again and runs correctly in all three modes (it ran before T588, now `AX_CAP_OUTLIVES_OWNER`; `match` works).
- [ ] `tests/run/view_of_temporary` (interp, native, native-O1; exact stdout): each form of the Scope; out of bounds in each of the two steps panics with exit code 101.
- [ ] `tests/ui/view_of_temporary`: a view of a temporary value, and a result kept after the real owner dies, are still refused, in each form that is accepted now. `tests/ui/array_move`: the changed help.
- [ ] `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`; memgate PASS; the task gate passes with failing ids within `_workspaces/baseline-failures.txt` and `0 WEAK-NATIVE` for the new tests.
- [ ] Report `_workspaces/reports/T588c-report.md` with exact `## Files changed`.

## Out of scope
- Control flow after `never` in statements (T599g), `docs/`, `bootstrap/axiom0/`.

## Log
- 2026-12-28 created by architect (unblock-T559)
- 2026-12-28 orchestrator: N1 added from the T588 check.
