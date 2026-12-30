---
id: T534c
title: E13.1 — A `@naked` body keeps its control flow: `loop {}` must not compile to zero bytes
phase: P13-low-level-systems-unsafe-frees
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T534a]
priority: 0
status: done
attempts: 1
paths: [compiler/target/x64/frame.ax, compiler/driver/stages/objemit.ax, tests/encode/naked_body, tests/link/freestanding]
locks: [_workspaces/baseline-failures.txt]
spec: [spec/SPEC-52-freestanding-runtime-composition.md, spec/SPEC-50-unsafe-ub-ffi.md]
covers: [REQ-OWNER-008, REQ-OWNER-011]
started: 2026-12-28 18:39:06
finished: 2026-12-28 19:59:42
---
# T534c — E13.1 — A `@naked` body keeps its control flow: `loop {}` must not compile to zero bytes

## Goal
Silent miscompile since T534a (71b1252e): `@naked pub unsafe fn spin() -> never { loop {} }` emits no byte at all
(`--profile freestanding --emit obj`, `objdump -d`), so execution falls into the next function. Before T534a it was a
`jmp` to itself. The encoder for a naked frame in `compiler/target/x64/frame.ax` drops every machine instruction except
inline asm, including jumps and calls.

## Scope
- A naked function still has no prologue, spill, register save or epilogue (AXS-FRE-013), and everything else the body
  means is emitted: jumps and their fixups first.
- Check every other divergent or empty-epilogue naked body: `loop {}`, `while true {}`, a loop around `asm`, `if`/`else`
  around `asm`, a call of a `-> never` function (statement and tail), a call of an ordinary function, `panic` /
  unreachable, a `-> never` body that only has `asm`, an empty `()` body. Each one is encoded correctly or refused with a
  diagnostic that says what to write (REQ-OWNER-014). No instruction is dropped silently. Divergent `extern "interrupt"`
  bodies are checked too.

## Acceptance
- [ ] A test in `tests/encode/naked_body` checks the emitted bytes of each function (exact bytes of `loop {}`, a self
      jump; a non-empty body wherever the source diverges), at `-O0` and `-O1`, COFF, and ELF where the target supports
      it. It fails at HEAD.
- [ ] `run`/interp (where the oracle runs the body) and native `-O0`/`-O1` agree on a naked body with a loop that leaves
      through `asm`; where the oracle refuses `asm`, the native legs compare exact output.
- [ ] `link/freestanding/freestanding_image.test` and
      `conformance/p13/e13_3_freestanding_runtime/freestanding_pe_audit.test` pass; their two lines are removed from
      `_workspaces/baseline-failures.txt`.
- [ ] `FIXED-POINT (O1) OK`; the task gate passes; report `_workspaces/reports/T534c-report.md`.

## Out of scope
- New assembler instructions or labels (T699c). `docs/`, `bootstrap/axiom0/`.

## Notes
- Side finding of the sweep, not bisected: in a freestanding `@entry` body, `unsafe { spin() }` as the tail expression
  with `spin() -> never` gives `AX_VERIFY_CALL_SIGNATURE: call destination type mismatch`. Reproduce it; if the fix is
  outside `paths`, report a follow-up with the repro.

## Log
- 2026-12-28 created by axiom-architect (full sweep 18, HEAD df6737fc; `_workspaces/reports/fullrun-18.md`)
- 2026-12-28 orchestrator: priority 0 -> 10. The owner wants the tasks already in progress (T588, T559, T066) finished first and then a stop; still the first task to run after them.
- 2026-12-28 orchestrator: priority back to 0; T559 and T066 are done. frame.ax now contains the T066 changes.
- 2026-12-28 18:39:06 started (attempt 1) T534c-impl
- 2026-12-28 19:59:42 accepted by QA -> done
- 2026-12-30 10:10:51 reconciled: nothing to commit (already in history under another subject)
