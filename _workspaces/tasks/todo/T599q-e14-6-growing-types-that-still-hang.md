---
id: T599q
title: E14.6 — Three growing types still hang the compiler; a depth limit where instances are made
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T599k]
priority: 100
status: todo
attempts: 0
paths: [compiler/types/check/inst_depth.ax, compiler/mir/lower/mono.ax, compiler/traits/mono.ax, tests/ui/compiler_ends, tests/run/checker_limits]
spec: [spec/diagnostics.md]
covers: []
---
# T599q — E14.6 — Three growing types still hang the compiler; a depth limit where instances are made

## Goal
No program makes the compiler run without end by growing a type. It ends with `AX_TYPE_INSTANTIATION_DEPTH`.

## Context
Found in the review of T599k (`fd0ab615`), which is right for the forms it names. Programs in `_workspaces/reports/T599q/`:

| program | form | result |
|---|---|---|
| `wrapped_err.ax` | `outer<Y>() { count<W<Y>>() }`: the head comes from a wrapped argument | hangs, also before T599k |
| `method_err.ax` | the call comes from a method of a generic type | hangs |
| `netgrow_err.ax` | grows by two layers in one function, shrinks by one in the next | hangs, also before T599k |

`updown_ok.ax`, `reset_ok.ax`, `swap_ok.ax`, `shrink_ok.ax`, `unused_ok.ax` are right programs and are accepted.

The check on the call graph can only find the forms it was written for. Add the limit of 128 also where an instance is made
(MIR lowering, monomorphisation), as the last line of defence, with the span of the call that asked for the instance. Keep the
graph check for its better message.

## Acceptance
- [ ] The three programs end with `AX_TYPE_INSTANTIATION_DEPTH` in less than 5 seconds, in `check`, `run` and `build`.
- [ ] The five right programs stay accepted; all of them are tests.
- [ ] A type nested 100 deep that does not grow is still accepted.
- [ ] Report `_workspaces/reports/T599q-report.md` with exact `## Files changed`.

## Out of scope
- Editing `docs/` or `bootstrap/axiom0/`.

## Log
- 2027-01-01 created by the review of T599k
