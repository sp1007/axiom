---
id: T564a
title: E14.3 — `flatten` over a generator of generators, and capturing closures in the `std.iter` adapters
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T564]
priority: 100
status: done
attempts: 1
paths: [std/iter, compiler/types/check, compiler/traits, compiler/mir/lower, compiler/mir/gen_lower.ax, compiler/verify/verifier.ax, tests/run/iter_gen, tests/ui/iter_gen]
spec: [spec/SPEC-62-generators.md]
covers: []
started: 2027-01-02 13:25:38
finished: 2027-01-02 14:40:16
---
# T564a — E14.3 — `flatten` over a generator of generators, and capturing closures in the `std.iter` adapters

## Goal
The obvious forms work (REQ-OWNER-014): `flatten(gg())` where `gg` yields generators, and
`map(g(), |v: i32| -> i32 { v * k })` with a captured `k`.

## Context
Found in the review of T564 (`bca1b186`). Programs in `_workspaces/reports/T564a/`.

1. `flat_i32.ax`, `flat_plain_struct.ax`, `flat.ax`: the compiler accepts `flatten` over `Yield<Yield<T>>`, then the
   interpreter panics with `unresolved function call` and the native build fails with
   `AX_LINK_UNDEFINED_SYMBOL: next`. The report of T564 names this gap, but nothing tells the user. AXS-GEN-024 lists
   `flatten` among the adapters that compose over generators.
2. `clos.ax`: the adapters take `fn(A) -> B`, so a closure that captures is refused with `AX_TYPE_UNKNOWN` ("add an
   annotation"), which no annotation fixes.
3. `own.ax` is right (drop order of every adapter with droppable items); keep it as a test.

## Acceptance
- [ ] The programs above are tests in `tests/run/iter_gen` with exact output, interpreter and native `-O0`/`-O1`.
- [ ] `map`, `filter` and `fold` take any `Fn`/`FnMut` value, without a heap allocation; a captured value is dropped once.
- [ ] A form that stays unsupported is refused in the type checker with a message that says what to write instead, never by
      the linker.
- [ ] Report `_workspaces/reports/T564a-report.md` with exact `## Files changed`.

## Out of scope
- Fusion (T565). Editing `docs/` or `bootstrap/axiom0/`.

## Log
- 2027-01-01 created by the review of T564
- 2027-01-02 16:47:31 started (attempt 1) T564a-impl
- 2027-01-02 20:21:14 requeue: quota exhausted; the change is parked (infrastructure failure: attempt refunded)
- 2027-01-02 implemented (STATUS: COMPLETE), QA had not finished. The work is in `_workspaces/parked/local-0102/T564a.patch` (base `944750f6`) with its report: start with `git apply` of it, then read it critically and go on
- 2027-01-02 13:25:38 started (attempt 1) T564a-impl
- 2027-01-02 14:40:16 accepted by QA -> done
