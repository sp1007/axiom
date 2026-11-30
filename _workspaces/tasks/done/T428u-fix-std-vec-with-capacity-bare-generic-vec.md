---
id: T428u
title: Fix — `std.alloc.vec.vec_with_capacity<S>` fails to type-check for any struct `S` (bare `Vec` in a generic fn of std/alloc/vec.ax)
phase: P11-concurrency-async
owner: axiom-stdlib
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: []
priority: 45
status: done
attempts: 1
paths: [tests/std/alloc/vec_generic_struct]
locks: [std/alloc/vec.ax]
spec: [spec/SPEC-02-grammar.md, spec/SPEC-20-selfhost.md]
covers: [REQ-COL-004]
started: 2026-12-01 02:54:08
finished: 2026-12-01 06:38:45
---
# T428u — `Vec<T>` constructors are generic over every `T`

## Why
`_workspaces/reports/T428l-report.md` Follow-up 2. `std.alloc.vec.vec_with_capacity<S>(4)` for a struct `S` (std
`String` or a user struct) fails with `AX_TYPE_MISMATCH` at `std/alloc/vec.ax:53` and `:62`; `i32` works. The function
is declared `pub fn vec_with_capacity<T>(capacity: usize) -> Vec` and builds `Vec { ptr: .. as *mut T, .. }` — the
generic arguments of `Vec` are omitted. It blocks replacing the module-local `Vec` of `std.process` by
`std.alloc.vec.Vec`.

## Scope
1. Write the generic arguments everywhere in `std/alloc/vec.ax` (`-> Vec<T>`, `Vec<T> { .. }`, other bare `Vec` uses in
   generic items); grep the rest of `std/` for the same bare-generic pattern in signatures of generic fns and fix the
   hits inside `std/alloc/vec.ax` only (list the others in the report as follow-ups).
2. Tests in `tests/std/alloc/vec_generic_struct/` (`modes: interp native`, exact `// stdout:`): `vec_with_capacity`,
   `vec_new`, push/get/len/drop with a user struct, with `std.text.string.String` elements (each String dropped exactly
   once), and with `i32`.
3. If the typeck behaviour with the bare `Vec` is itself wrong (a bare generic struct name in a type position should
   either be inferred or give a clear diagnostic, not a mismatch deep inside the body), report it as a follow-up with a
   minimal repro; do not edit `compiler/types`.

## Acceptance
- [ ] New tests pass in interp, native, native-O1 (WEAK-NATIVE 0); `tests/std/**`, `tests/run/**` pass; stage-2 fixed
      point holds.
- [ ] Report with an exact `## Files changed`.

## Out of scope
- Replacing `std.process`'s local `Vec` (separate follow-up once this lands).

## Log
- 2026-11-30 created by architect (`_workspaces/reports/triage-2026-11-30-followups.md`)
- 2026-12-01 02:54:08 started (attempt 1) 
- 2026-12-01 06:38:45 accepted by QA -> done
