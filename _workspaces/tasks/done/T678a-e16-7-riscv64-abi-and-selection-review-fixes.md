---
id: T678a
title: E16.7 — RISC-V 64: variadic pairs, `MIN % -1`, 32-bit add, float compares and large frames
phase: P16-targets-platforms
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T678]
priority: 10
status: done
attempts: 1
paths: [compiler/abi/riscv64, compiler/target/riscv64/isel, tests/mc/riscv64_isel]
spec: [spec/SPEC-87-riscv64-linux.md]
covers: []
started: 2027-01-01 00:15:14
finished: 2027-01-01 00:39:37
---
# T678a — E16.7 — RISC-V 64: variadic pairs, `MIN % -1`, 32-bit add, float compares and large frames

## Goal
The plans of T678 follow SPEC-87 in the five places below. The encoder (T679) builds on them, so fix them first.

## Context
Found in the review of T678 (`0c434ada`) with a probe that runs `rv64_classify_variadic`, `rv_select` and `rv_frame_plan`.

1. **Variadic 16-byte aligned values (AXS-RV64-027).** With an odd next register the value goes to the stack and all later
   arguments follow it. The rule is to skip one register and use the next even pair: with 1, 3 or 5 registers used the value
   belongs in `a2:a3`, `a4:a5`, `a6:a7`. Only `a7` left (7 used) means the stack. `rv64_general_loc`, `_gpr_next` and
   `_stack` each decide this again; decide it once.
2. **`rv_div_guards(signed, remainder)`** leaves out the `MIN / -1` guard. AXS-RV64-014 asks for it for `/` and `%`, and Axiom
   panics on `MIN % -1` ("arithmetic overflow", interpreter and native). Assertion 73 of the probe expects the wrong value.
3. **32-bit wrapping add**: `rv_select` answers `LIR_OP_ADD` with `type_bits = 32` with `OP_RV_ADD`, status OK. It needs the
   `W` form (sign-extended result), so `RV_SEL_NO_OPCODE` until the table has it.
4. **Float compare and branch**: `LIR_OP_CMP` / `LIR_OP_COND_BRANCH` with `is_float` get `OP_RV_SLT` / `OP_RV_BEQ`, integer
   instructions. Float compares need `FEQ/FLT/FLE` and a rule for NaN on `!=`, `<=`, `>=`.
5. **Frames over 2048 bytes**: the plan stores `ra`, `s0` and the saved registers at `[sp + frame_size - 8]` and down, for
   example `SD 40024(sp)`; a store takes a signed 12-bit offset. Allocate the save area first, store, then allocate the rest
   (and the reverse in the epilogue), or plan the address in a scratch register. State the choice in SPEC-87 AXS-RV64-030.

## Acceptance
- [ ] Classification test: 0 to 8 registers used before a variadic `i128`, each followed by one integer, against a table
      written from the psABI, not from the code. Also compared with `clang --target=riscv64-linux-gnu -S` where clang exists.
- [ ] Selection test over every LIR operation with 8, 16, 32 and 64 bits, integer and float: a status OK is allowed only for
      an opcode whose operand type and width are right.
- [ ] Frame test: every step of prologue and epilogue is encodable (simm12) for frames from 16 bytes to 1 MB.
- [ ] Assertion 73 is corrected. The same five questions are answered for `compiler/target/aarch64` in the report.
- [ ] Report `_workspaces/reports/T678a-report.md` with exact `## Files changed`.

## Out of scope
- The encoder (T679). Editing `docs/` or `bootstrap/axiom0/`.

## Log
- 2027-01-01 created by the review of T678
- 2027-01-01 00:15:14 started (attempt 1) T678a-impl
- 2027-01-01 00:39:37 accepted by QA -> done
