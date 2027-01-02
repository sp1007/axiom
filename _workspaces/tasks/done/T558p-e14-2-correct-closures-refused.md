---
id: T558p
title: E14.2 — Correct closures are refused with internal errors: `return` at the end, `Fn` parameters, several callable bounds
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T558i, T558j, T599g]
priority: 15
status: done
attempts: 1
paths: [compiler/types/check, compiler/traits/solver.ax, compiler/mir/builder.ax, compiler/interp, compiler/own, compiler/driver/pipeline.ax, tests/run/closure_forms, tests/ui/closure_forms]
spec: [spec/SPEC-10-ownership.md, spec/SPEC-03-core-semantics.md]
covers: [REQ-OWNER-014]
started: 2027-01-02 02:09:37
finished: 2027-01-02 03:25:57
---
# T558p — E14.2 — Correct closures are refused with internal errors: `return` at the end, `Fn` parameters, several callable bounds

## Goal
`check`, `run` and `build` accept the same closure programs, and no user sees an `AX_VERIFY_*` code. Today:

| Program | Result |
|---|---|
| `let c = \|k: i32\| -> i32 { let mut s = 0; s = s + k; return s; }` (`closret.ax`), also `\|\| -> i32 { return 5 }` | `AX_VERIFY_TYPE_MISMATCH` (reproduced 2026-12-25) |
| `once<F: FnOnce<R>>(f: F)` declared before `often<F: Fn<i32>>(f: F)`; a call of `often` (`u1.ax`) | `AX_TYPE_MISMATCH`: the call takes the result type of the other function's bound (reproduced) |
| some calls through an `F: Fn` parameter in the interpreter (T558i report, follow-up 3) | `AX_VERIFY_CALL_SIGNATURE`; native code runs them |
| a trait method on `S<closure>` that calls the closure twice (`trait_gen.ax`) | `check` accepts, `run` and `build` refuse (reproduced). The program is wrong when the closure is `FnOnce` |
| `v.x = ..` on a captured `mut_view` parameter; asm `out(..)` into a captured variable (T558i report, follow-up 5) | refused by the verifier |

## Scope
- Run every row on the HEAD of the day first; T558i and T558j touch the same code.
- `return` in a closure body in every position; the callable bound belongs to its own type parameter; one signature for the call in interpreter and native code; captured `mut_view` parameters are written through the capture.
- For the fourth row `check` gives the error, at the second call, for the instance that is used.
- The random programs of the check of T799g gave `AX_VERIFY_CALL_SIGNATURE` in `check` 160 times without a reduced case: write a small generator for functions, closures and traits (the one of T558i, `_workspaces/artifacts/T558i/qa1/fuzz.py`, is a start), reduce what it finds, and fix or
  report it. One reduced case is known: `use std.fs.write` and `write("a.txt", "abc")` (a `Str` where `view<[u8]>` is expected) must be a type error or work (T599b decides which).

## Acceptance
- [ ] `tests/run/closure_forms` (interp, native, native-O1; exact stdout) and `tests/ui/closure_forms`: every row, each with variants: nested, captured by view and by value, passed on, stored in a struct.
- [ ] 500 generated programs: `check` never gives an `AX_VERIFY_*` code; interpreter and native output are equal.
- [ ] `FIXED-POINT (O1) OK`; the task gate passes; report `_workspaces/reports/T558p-report.md` with exact `## Files changed`.

## Out of scope
- Closures in trait default methods (T558j), escaping into threads (T558m). `docs/`, `bootstrap/axiom0/`.

## Notes
- Programs: `_workspaces/parked/T558i-findings/x4.ax`, `u1.ax`, `trait_gen.ax`; `_workspaces/parked/arch-findings-1225/closret.ax`.

## Log
- 2026-12-25 created by architect (arch-findings-1225; found by T558i and its checks, and by the check of T799g)
- 2027-01-02 02:09:37 started (attempt 1) T558p-impl
- 2027-01-02 03:25:57 accepted by QA -> done
