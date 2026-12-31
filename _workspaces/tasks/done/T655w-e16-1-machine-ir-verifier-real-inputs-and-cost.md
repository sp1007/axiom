---
id: T655w
title: E16.1 — Machine IR verifier: rules that check nothing, and its cost
phase: P16-targets-platforms
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T655]
priority: 12
status: done
attempts: 1
paths: [compiler/backend/verify_mc, compiler/backend/session.ax, compiler/target/isa, tests/selfhost/backend, tests/mc, compiler/target/x64/encode.ax, compiler/target/x64/frame.ax, tests/encode, tests/selfhost/encode, tests/selfhost/isel]
spec: [spec/SPEC-81-target-desc-isa-conformance.md]
covers: []
started: 2026-12-31 09:19:20
finished: 2026-12-31 11:56:54
---
# T655w — E16.1 — Machine IR verifier: rules that check nothing, and its cost

## Goal
Found by the review of T655 (2026-12-31):
1. Two rules cannot fail in the compiler: `compiler/backend/session.ax` passes the same mask as "used" and "saved" callee-saved registers and sets `has_stack_probe = true`. They are tested only with hand-made input.
2. The pass `mverify` takes 1.8 s of the self-build (0.06 s before T655; 3.7 s before the review made the table look-up direct). What is left is mostly `[64]MachineInstr` passed by value.

## Scope
- Take both facts from the emitted frame (prologue instructions), not from the plan that produced it.
- Pass the instruction window by `view`.

## Acceptance
- [ ] A frame with one save removed, and one large frame without its probe, are refused through the session path (test that changes the frame, not the context).
- [ ] `mverify` in the self-build at most 0.5 s, measured with `--time-passes`, before and after in the report.
- [ ] Self-build output byte-identical before and after.
- [ ] Report `_workspaces/reports/T655w-report.md` with exact `## Files changed`.

## Out of scope
- `docs/`, `bootstrap/axiom0/`.

## Log
- 2026-12-31 created by the review of branch `muse`
- 2026-12-31 09:19:20 started (attempt 1) T655w-impl

- 2026-12-31 architect: paths extended encode.ax/frame.ax per BLOCKED round 0 (probe threshold >=4096 per SPEC-81).

- 2026-12-31 architect: paths extended tests/encode, tests/selfhost/encode, tests/selfhost/isel per BLOCKED round 2.
- 2026-12-31 11:56:54 accepted by QA -> done
