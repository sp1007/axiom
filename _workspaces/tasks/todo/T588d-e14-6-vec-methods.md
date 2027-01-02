---
id: T588d
title: E14.6 — `Vec` has methods: `Vec.new()`, `v.push(x)`, `v.pop()`, `v.len()`
phase: P14-comptime-2-0-reflection-genera
owner: axiom-stdlib
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T588a]
priority: 19
status: todo
attempts: 0
paths: [std/alloc/vec.ax, std/alloc, std/core, tests/run/vec_methods, tests/ui/vec_methods]
spec: [spec/SPEC-11-capability.md, spec/SPEC-03-core-semantics.md]
covers: [REQ-OWNER-014, REQ-OWNER-017]
---
# T588d — E14.6 — `Vec` has methods: `Vec.new()`, `v.push(x)`, `v.pop()`, `v.len()`

## Goal
`Vec` has only free functions: `vec_push(mut_view(v), x)`. The methods need no change of the language: the reviewer added `new`, `len`, `push` and `pop` to a copy of `std/alloc/vec.ax` and
`let mut v = Vec.new(); v.push(3); v.pop()` compiles, infers the element type and runs (`main` `4b17833b`).

## Scope
- `impl<T> Vec<T>`: `new`, `with_capacity`, `len`, `capacity`, `is_empty`, `push`, `pop`, `clear`, `reserve`, `set`, `insert`, `remove`, `swap_remove`, `truncate`, `swap`, `extend` from a slice. Each calls the free function where one exists. `insert`, `remove`, `swap_remove`, `swap` out of range panic like an array index; `pop` of an empty list is `Option.None`.
- The free functions stay: the compiler uses them and axiom0 compiles them. If axiom0 cannot read the `impl`, put the methods in a file that it does not read, and say so.
- `a.len()` and `a.is_empty()` for arrays, slices and `str` are refused today (`AX_TYPE_UNKNOWN_FIELD`, only `len(a)` works): make them work in the same way, if that needs no change of the type checker beyond method lookup; otherwise open a task with the finding.

## Acceptance
- [ ] `tests/run/vec_methods` (interp, native, native-O1, exact stdout): every method, with droppable elements and drop counts, zero-sized and over-aligned elements, growth, the panics, type inference from the first `push`.
- [ ] `tests/ui/vec_methods`: `push` through a read `view`, a wrong element type, a method that does not exist (the message names `Vec<T>`).
- [ ] The compiler does not grow by more than 1 % in size or build memory; numbers in the report.
- [ ] `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`, `tools/axiom0_parse_check.py`; all of `run/`, `ui/`, `std/`; report `_workspaces/reports/T588d-report.md` with exact `## Files changed`.

## Out of scope
- `v[i]` and `for x in v` (T599t), `v.push(v.len())` (T599z). Other collections (T900-T903).

## Log
- 2027-01-02 split from T599t by the reviewer, at the request of the owner
