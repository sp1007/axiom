---
id: T599j
title: E14.6 — Recursion over an associated type that grows hangs the compiler
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T599f]
priority: 12
status: done
attempts: 1
paths: [compiler/traits, compiler/types/check, compiler/syntax/parse.ax, tests/ui/compiler_ends, tests/run/checker_limits, tests/build/out_of_memory]
spec: [spec/diagnostics.md]
covers: []
started: 2026-12-31 09:19:20
finished: 2026-12-31 09:47:34
---
# T599j — E14.6 — Recursion over an associated type that grows hangs the compiler

## Goal
T599f promises that the compiler always ends with a message. Three places are left (found by the review of 2026-12-31, reproduced on Windows):

1. This program keeps `check` busy without end (stopped after 60 s; `main` before T599f did the same), at about 20 MB, so no memory limit ends it either:
```
trait List {
    type Tail: List
    fn is_end() -> bool
}
struct Nil { x: i32 }
struct Cons<T> { t: T }
impl List for Nil {
    type Tail = Nil
    fn is_end() -> bool { true }
}
impl<T: List> List for Cons<T> {
    type Tail = Cons<Cons<T>>
    fn is_end() -> bool { false }
}
fn count<L: List>() -> i32 {
    if L.is_end() { 0 } else { 1 + count<L.Tail>() }
}
fn main() -> i32 { print_int(count<Cons<Cons<Cons<Nil>>>>() as i64); print("\n"); 0 }
```
   T599f refused it through the weight of `T.Tail` in the growth graph, but by the same rule it refused the right program whose `type Tail = T` shrinks
   (`tests/run/checker_limits/assoc_type_recursion_ok.ax`). The review took `TY_ASSOC` out of the graph. Expected: `AX_TYPE_INSTANTIATION_DEPTH` at the call.
2. `count<Cons<Cons<...>>>()` with 18 or more nested generic arguments is taken for a chained comparison (`AX_PARSE_CHAINED_COMPARISON`): the look-ahead of the parser gives up at a fixed depth. 16 levels work.
3. `tests/build/out_of_memory` prints "passed" on Windows without testing anything.

## Scope
- 1: find the unbounded work first (sample the process), then bound it. Do not guess a sign for `T.Item` in the graph: the impl decides whether it grows.
- 2: no fixed look-ahead depth, or a message that names the real limit.
- 3: test it on Windows with a job object memory limit, or report SKIP with the reason.

## Acceptance
- [ ] The program above ends within 2 s with `AX_TYPE_INSTANTIATION_DEPTH` at line 16; `assoc_type_recursion_ok.ax` still prints 3.
- [ ] A call with 100 nested generic arguments parses.
- [ ] `out_of_memory` on Windows tests the limit or is counted as SKIP.
- [ ] Report `_workspaces/reports/T599j-report.md` with exact `## Files changed`.

## Out of scope
- `docs/`, `bootstrap/axiom0/`.

## Log
- 2026-12-31 created by the review of branch `muse`
- 2026-12-31 09:19:20 started (attempt 1) T599j-impl
- 2026-12-31 09:47:34 accepted by QA -> done
