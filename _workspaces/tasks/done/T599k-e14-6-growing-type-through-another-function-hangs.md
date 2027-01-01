---
id: T599k
title: E14.6 — A type that grows through an associated type hangs when another generic function stands between
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T599j]
priority: 12
status: done
attempts: 1
paths: [compiler/traits, compiler/types/check, compiler/typeck_traits, tests/ui/compiler_ends, tests/run/checker_limits]
spec: [spec/diagnostics.md]
covers: []
started: 2026-12-31 21:55:13
finished: 2026-12-31 23:04:30
---
# T599k — E14.6 — A type that grows through an associated type hangs when another generic function stands between

## Goal
T599j reports `count<L.Tail>()` with `type Tail = Cons<Cons<T>>` when a concrete call selects that impl for `count` itself.
With one more generic function in between, `check` still runs without end (stopped after 60 s, `main` before T599j too):
```
fn outer<X: List>() -> i32 { count<X>() }
fn main() -> i32 { print_int(outer<Cons<Cons<Nil>>>() as i64); 0 }
```
(the rest as in `tests/ui/compiler_ends/assoc_growing_err.ax`)

The depth limit in `mono_find_or_create_inst` (128) should end this within a second, because each step only adds one level.
It does not. A list of 126 levels that shrinks builds in 0.4 s, so depth alone is not the cost.

Find why the limit is not reached and fix that. Do not widen the estimate in `inst_depth.ax`: its first version refused
right programs (`tests/run/checker_limits/assoc_{zip,wrap,indirect,once}_ok.ax`), because whether an associated type grows is
known only for the impl that is really selected.

## Acceptance
- [ ] The program above ends in under 2 s with `AX_TYPE_INSTANTIATION_DEPTH`; ui test. The same with two functions that call each other.
- [ ] The four `assoc_*_ok` tests, `assoc_type_recursion_ok` and `assoc_growing_err` still pass.
- [ ] The report names the cause of the missing limit, with a measurement.

## Log
- 2026-12-31 21:55:13 started (attempt 1) T599k-impl
- 2026-12-31 23:04:30 accepted by QA -> done
