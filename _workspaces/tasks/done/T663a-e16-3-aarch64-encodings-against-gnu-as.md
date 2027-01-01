---
id: T663a
title: E16.3 — AArch64 encoder: 54 of 603 words differ from GNU as
phase: P16-targets-platforms
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T663]
priority: 0
status: done
attempts: 1
paths: [compiler/target/aarch64/encode, tests/encode/aarch64]
spec: [spec/SPEC-83-aarch64-linux.md]
covers: []
started: 2027-01-01 01:06:56
finished: 2027-01-01 02:05:27
---
# T663a — E16.3 — AArch64 encoder: 54 of 603 words differ from GNU as

## Goal
Every word of `compiler/target/aarch64/encode` equals the word of a real assembler, and a form that does not exist is refused.

## Context
`python _workspaces/reports/T663a/a64_as_diff.py <axiomc.exe> <work dir>` (from the repository root, needs `aarch64-linux-gnu-as`
in WSL) calls 603 forms and compares them. At `122a3f22` 54 are wrong:

| form | result |
|---|---|
| `a64_enc_neon_fp3` FSUB / FMUL (4S, 2D) | encodes `faddp` / `fmulx`: a wrong number without an error |
| `a64_enc_ccmp_reg/_imm` with `is_ccmn` | encodes `ccmp` (bit 30 is already set in the base) |
| `a64_enc_fmadd` FNMADD / FNMSUB | sets bit 23 (type) instead of bit 21 (`o1`): not a valid instruction |
| `a64_enc_fcmp` with `rm = 31` | the comment says "compares to zero", the word compares with register 31 |
| `a64_enc_atomic_single` LDAPR | encodes `ldar` |
| `a64_enc_logical_imm` with `sf = false` | refuses every 32-bit immediate (the period check runs over 64 bits) |
| `_ldst_unsigned/_imm9/_reg`, size 4 with `opc = 3`, size 8 with `opc = 2` or `3` | accepted; they are `prfm` or unallocated |

The expected words in the probe are said to come from clang; these forms are missing there or were not compared.

## Acceptance
- [ ] The comparison reports 0 wrong, with more registers and values per form (0, 15, 30, 31; the limits of each immediate), and
      becomes a test: run against `aarch64-linux-gnu-as` or `clang --target=aarch64-linux-gnu` where one exists, with the
      words stored in the repository for machines that have neither.
- [ ] `fcmp` with zero is a separate function or parameter; register 31 stays usable.
- [ ] The same comparison is part of the acceptance of the RISC-V encoder (T679): add it to that task.
- [ ] Report `_workspaces/reports/T663a-report.md` with exact `## Files changed`.

## Out of scope
- Editing `docs/` or `bootstrap/axiom0/`.

## Log
- 2027-01-01 created by the review of Claude
- 2027-01-01 01:06:56 started (attempt 1) T663a-impl
- 2027-01-01 02:05:27 accepted by QA -> done
