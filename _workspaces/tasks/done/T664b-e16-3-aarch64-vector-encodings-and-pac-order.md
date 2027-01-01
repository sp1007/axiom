---
id: T664b
title: E16.3 — AArch64 vectors: wrong source register in ZIP/UZP/TRN, missing .2D forms, PAC order
phase: P16-targets-platforms
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T664a, T664]
priority: 0
status: done
attempts: 1
paths: [compiler/target/aarch64, tests/encode/aarch64, tests/lir/aarch64_simd, tests/run/aarch64_asm]
spec: [spec/SPEC-83-aarch64-linux.md]
covers: []
started: 2027-01-01 03:14:36
finished: 2027-01-01 03:38:50
---
# T664b — E16.3 — AArch64 vectors: wrong source register in ZIP/UZP/TRN, missing .2D forms, PAC order

## Goal
Every encoder of `compiler/target/aarch64/encode` is compared with a real assembler, and the vector plan and the encoder agree.

## Context
Found in the review of T664a (`8967d73f`) with
`python _workspaces/reports/T664b/a64_vec_as_diff.py <axiomc.exe> <work dir>`: 27 of 87 words are wrong.

1. **ZIP1/2, UZP1/2, TRN1/2 read the wrong register** when the first source is even: the base `0x4E000820` already holds the bit
   of source register 1. `zip1 v1.16b, v2.16b, v3.16b` becomes `zip1 v1.16b, v3.16b, v3.16b`. Every golden word of
   `aarch64_simd_probe.ax.in` uses source register 1, so the probe passes. The base is `0x4E000800`.
2. **`trn1/trn2 .2d` exist** (`4ec32841`). Encoder and plan refuse them and two tests demand the refusal.
3. **Plan and encoder disagree**: `a64_neon_plan` answers OK for ADD, SUB and CMEQ with 64-bit lanes and `a64_enc_neon3` refuses
   them. The forms exist (`add v1.2d, v2.2d, v3.2d` = `4ee38441`).
4. `a64_as_diff.py` was not extended by T664a, so leg 1 of the T664 suite ("compares every encoder form") is not true.
5. **PAC order.** The comment of `a64_hardened_plan` puts `PACIASP` "after the frame is set up". LR would then reach the stack
   unsigned, and SP would differ from the entry SP that unwinders assume. Sign at the entry before LR is stored;
   authenticate after LR is loaded and SP is back. `paciasp` is also a landing pad for calls, so `bti c` is not needed there.
   State this in SPEC-83 and carry the order in the plan, not only in a comment.

## Acceptance
- [ ] The comparison covers every `pub fn a64_enc_*`: the test fails when a new encoder has no entry. Each register field is
      tried with an even and an odd number that differ between fields. 0 wrong.
- [ ] For every operation and lane width, a plan with status OK gives a word, and a refused one does not exist in GNU `as`.
- [ ] The prologue and epilogue order of point 5 is tested as a sequence of steps.
- [ ] Report `_workspaces/reports/T664b-report.md` with exact `## Files changed`.

## Out of scope
- Editing `docs/` or `bootstrap/axiom0/`.

## Log
- 2027-01-01 created by the review of Claude
- 2027-01-01 03:14:36 started (attempt 1) T664b-impl
- 2027-01-01 03:38:50 accepted by QA -> done
