---
id: T599f
title: E14.6 — The compiler always ends with a message: no stack overflow, no endless instantiation, no silent end without memory
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T558i, T651f, T558n]
priority: 14
status: done
attempts: 1
paths: [compiler/types, compiler/traits, compiler/kernel/arena.ax, compiler/driver/pipeline.ax, compiler/diag, spec/diagnostics.md, tests/ui/compiler_ends, tests/build/out_of_memory, tests/selfhost/traits]
spec: [spec/SPEC-04-core-extensibility.md, spec/SPEC-76-performance-contract.md]
covers: [REQ-OWNER-014, REQ-OWNER-012]
started: 2026-12-30 15:38:38
finished: 2026-12-31 03:42:22
---
# T599f — E14.6 — The compiler always ends with a message: no stack overflow, no endless instantiation, no silent end without memory

## Goal

| Input | Today (2026-12-25) |
|---|---|
| `impl [S { a: 4 }.n()]u8 { .. }` where `n` is a method of `S` (`arrlen.ax`) | `check` ends with 0xC00000FD (stack overflow), no text |
| `fn f<T>(t: T, n: i32) -> i32 { if n == 0 { 0 } else { f(A { v: t }, n - 1) } }` (`growing.ax`) | the compiler runs until it is stopped, memory grows |
| two generic types that contain each other with growing arguments (T558a check, round 3) | the same |
| no memory left (a commit limit on the process) | 0xC0000005, no text |

## Scope
- An array length in the self type of an impl that needs method lookup, which needs the self types of all impls: either evaluate it with that impl marked as "in work", or refuse it at the length with a message (`write the number, or a const`). Search for other cycles between
  constant evaluation, impl index and layout; a cycle is an error at its place, never a recursion without end.
- Instantiation has a depth limit on the nesting of type arguments (not a limit on the number of instances); the error stands at the call that grows the type and shows the chain shortened: `f<A<A<A<i32>>>>`. It is far above what real programs need; write the number into SPEC-04
  proposal text in the report. `check`, `run` and `build` give the same error.
- `arena.ax` and every other direct `heap_alloc` of the compiler check for a null result and end with `AX_ICE_OUT_OF_MEMORY` (the code exists), exit code 3, with the size asked for and the hint `--low-memory`. The text is built without allocation.

## Acceptance
- [ ] `tests/ui/compiler_ends`: rows 1 to 3 with exact code and place, each in under 5 s.
- [ ] `tests/build/out_of_memory`: a job object (Windows) or `ulimit -v` (WSL) limits the compiler at three sizes: always the message and exit code 3, never a crash.
- [ ] A recursive data type through `Box`, a generic function that calls itself with the same type, and a chain of 40 nested instances still compile.
- [ ] `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`; memgate PASS; the task gate passes; report `_workspaces/reports/T599f-report.md` with exact `## Files changed`.

## Out of scope
- Time of nested generics in the own stage (T595). `docs/`, `bootstrap/axiom0/`.

## Notes
- Programs: `_workspaces/parked/arch-findings-1225/arrlen.ax`, `growing.ax` (start it with a time limit: it takes all memory).

## Log
- 2026-12-25 created by architect (arch-findings-1225; found by the checks of T799g, T558a, T558b)
- 2026-12-30 15:38:38 started (attempt 1) T599f-impl

- 2026-12-31 architect: paths extended tests/selfhost/traits per QA FAIL; memgate regression must be fixed or proven pre-existing.
- 2026-12-31 03:42:22 accepted by QA -> done
