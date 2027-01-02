---
id: T599v
title: E14.6 — The code after a call of a `-> never` function is a trap, not the next function
phase: P14-comptime-2-0
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T599r, T798a]
priority: 12
status: done
attempts: 1
paths: [compiler/target/x64, compiler/lir, tests/encode/naked_body, tests/run/never_call, compiler/backend/session.ax, tests/encode/axiom, _workspaces/baseline-failures.txt]
spec: [spec/SPEC-03-core-semantics.md]
covers: [REQ-OWNER-014]
started: 2027-01-02 01:49:13
finished: 2027-01-02 03:38:38
---
# T599v — E14.6 — The code after a call of a `-> never` function is a trap

## Goal
Since T599g the block after a `never` call has the terminator `unreachable`, for which x64 emits nothing: the epilogue is followed by `jmp` to the end of the function, and at `-O1` the code just stops. If the callee returns after all (a wrong `extern "C" fn f() -> never`, a naked or assembly function), the processor runs into the next function.
Before T599g the caller returned. `encode/naked_body/naked_body.test` fails: `nb_call_never_tail` has `48 83 ec 28 e8 .. 48 83 c4 28 e9 00 00 00 00` where `c3` was expected.

## Scope
- A block that ends in `unreachable` and can be entered ends in `ud2` (x64), at `-O0`, `-O1`, `-O2`; no epilogue and no dead moves before it. A block that no jump or call reaches is still left out.
- `@naked` bodies: `call; ud2` after a `never` call, also for the statement form. Adapt the two lines of the oracle and say why. A body that is only `loop {}` stays as it is.
- Say in the report what AArch64, RISC-V and WebAssembly do (WebAssembly has `unreachable`).

## Acceptance
- [ ] `encode/naked_body/naked_body.test` passes for Windows and Linux, and its line leaves `_workspaces/baseline-failures.txt`.
- [ ] `tests/run/never_call`: a program declares an `extern "C"` function as `-> never` that returns; it dies with an illegal instruction on `-O0`, `-O1`, `-O2` and prints nothing of the function that follows. `objdump` check: no function that ends in a `never` call falls through.
- [ ] Code size of `axiomc` in the report; `FIXED-POINT (O1) OK`; `STAGE0-GUARD OK`; groups `encode/`, `run/panic`, `run/generators`, `conformance/`; report `_workspaces/reports/T599v-report.md` with exact `## Files changed`.

## Out of scope
- `docs/`, `bootstrap/axiom0/`.

## Log
- 2027-01-02 created by the review of T599g and T599r
- 2027-01-02 01:49:13 started (attempt 1) T599v-impl

- 2027-01-02 architect: paths extended per BLOCKED.
- 2027-01-02 03:38:38 accepted by QA -> done
