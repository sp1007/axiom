---
id: T654a
title: E16.1 — ABI table: arguments that do not fit in registers follow the platform documents
phase: P16-targets-platforms
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T654, T655]
priority: 99
status: done
attempts: 1
paths: [compiler/abi/table, tests/run/target_desc, tests/selfhost/abi]
spec: [spec/SPEC-81-target-desc-isa-conformance.md]
covers: []
started: 2026-12-31 03:43:41
finished: 2026-12-31 06:52:22
---
# T654a — E16.1 — ABI table: arguments that do not fit in registers follow the platform documents

## Goal
`compiler/abi/table/mod.ax` (T654) is read by tests only; T662 (AArch64) will generate calls from it. Found by reading `call_conv_classify`; compare each with the platform document first:
1. AAPCS64: an aggregate of at most 8 bytes with X7 as the only free register goes to the stack (`gpr_next + 1 < 8`); it belongs in X7.
2. AAPCS64: after an integer, aggregate or HFA argument went to the stack, later arguments still take the free registers; the document closes that register file (NGRN or NSRN = 8). A 16-byte aligned integer pair starts at an even register (not on Darwin).
3. RISC-V LP64D: a 16-byte value with one register left is split between a7 and the stack; the table passes it by reference. Structs with float members use FPRs (the source says "simplified").
4. SysV and AAPCS64: a 16-byte vector on the stack takes 8 bytes and is not aligned to 16.
5. Win64: a 16-byte vector in the C ABI is passed by reference; the table gives an XMM register.
6. Darwin: small stack arguments are packed at their natural alignment; the integer and float branches use 8-byte slots.

## Acceptance
- [ ] The oracle test compares every row above with values produced by clang (`-target aarch64-linux-gnu`, `arm64-apple-macos`, `riscv64-linux-gnu`, `x86_64-pc-windows-msvc`, `x86_64-linux-gnu`), stored as text with the command that made them; not with values derived from the table.
- [ ] A row that is right already is named in the report with its evidence.
- [ ] `FIXED-POINT (O1) OK`; the task gate passes, failing ids within `_workspaces/baseline-failures.txt`, `0 WEAK-NATIVE` for the new tests.
- [ ] Report `_workspaces/reports/T654a-report.md` with exact `## Files changed`.

## Out of scope
- `docs/`, `bootstrap/axiom0/`.

## Log
- 2026-12-31 created by the review of branch `muse` (`_workspaces/reports/review-muse-2026-12-31.md`)
- 2026-12-31 03:43:41 started (attempt 1) T654a-impl
- 2026-12-31 06:52:22 accepted by QA -> done
