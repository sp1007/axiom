---
id: T655x
title: E16.1 — CI red on Windows since T655: the Machine IR verifier refuses a KCFI hash of 0x80000000 or more
phase: P16-targets-platforms
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T655]
priority: 0
ci_fix: true
status: done
attempts: 1
paths: [compiler/target/x64/isel.ax, compiler/target/isa/mod.ax, compiler/backend/verify_mc, compiler/backend/session.ax, tests/run/hardened, tests/ci-hosted-linux.list]
spec: [spec/SPEC-81-target-desc-isa-conformance.md]
covers: []
started: 2026-12-31 03:19:19
finished: 2026-12-31 03:41:05
---
# T655x — E16.1 — CI red on Windows since T655: the Machine IR verifier refuses a KCFI hash of 0x80000000 or more

## Goal
On `muse` at a9bfacae the hosted Windows subset (run on the owner's Windows machine, 9591 results) has one cause of failure:
```
error[AX_ICE_INTERNAL]: mverify failed for `call_binary` (code 208): immediate out of range
 --> tests/run/hardened/kcfi_valid_indirect_call.ax:23:1
```
Failing: `run/hardened/kcfi_valid_indirect_call.ax` (native, native-O1) and `run/hardened/check_hardened_traps.test`.

Cause: the hash is a `u32`; `compiler/target/x64/isel.ax` stores it with `kh as i64` (two places, `X64_MI_KCFI_CHECK`), so half of all hashes are above the signed 32-bit range that
`OP_X64_KCFI_R_I32` (`OC_IMM_S32`) allows. The program is right; whether it compiles depends on the function type.

## Scope
- Store the bit pattern: `(kh as i32) as i64` at both places. Tried by the reviewer on a9bfacae: all 27 hardened, KCFI and inline_target_features results pass, the emitted hash is the same (`imm as u32` in `frame.ax`).
- Check the other `OC_IMM_S32` descriptors for operands that are unsigned 32-bit values. Do not widen the verifier for ordinary ALU instructions: there the range check is right.

## Acceptance
- [ ] A test with one function type whose hash is below and one whose hash is at or above 0x80000000, interp, native and native-O1; the test states both hashes so that it cannot lose the case.
- [ ] `run/hardened` passes; the new test also runs in the Linux hosted subset if KCFI is supported there, otherwise the report says why not.
- [ ] CI green on Windows and Linux.
- [ ] Report `_workspaces/reports/T655x-report.md` with exact `## Files changed`.

## Out of scope
- `docs/`, `bootstrap/axiom0/`.

## Log
- 2026-12-31 created by the review of branch `muse`
- 2026-12-31 03:19:19 started (attempt 1) T655x-impl
- 2026-12-31 03:41:05 accepted by QA -> done
