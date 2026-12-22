---
id: T699d
title: E16.14 — unsafe asm .code16/.code32 modes, internal Abs16/Rel16 relocations and --format bin resolution
phase: P16-targets-platforms
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T313, T528, T699c]
priority: 142
status: todo
attempts: 0
paths: [compiler/target/x64/asm.ax, compiler/target/x64/encode.ax, compiler/target/x64/isel.ax, compiler/obj, compiler/link/linker.ax, compiler/link/mod.ax, compiler/diag/code.ax, tools/gen_encode_tests.py, tests/encode/axiom/gnu_as_vectors.ax, tests/encode/inline_asm_modes, tests/link/boot_relocs, tests/ui/inline_asm_modes]
spec: [spec/SPEC-92-boot-kernel-capability.md, spec/SPEC-55-fixed-address-declarations.md, spec/decisions/ADR-0057-boot-kernel-capability-primitives.md]
covers: [REQ-OWNER-011]
---
# T699d — E16.14 — `.code16`/`.code32` modes and boot relocations

## Goal
Real-mode and protected-mode boot stubs can be written in `@naked` functions with `unsafe asm`
(ADR-0057 D4), and `--format bin` images resolve their 16/32-bit references.

## Scope
- Assembler modes `.code16`, `.code32`, `.code64` (SPEC-92). Each mode applies its own operand-size
  and address-size defaults with `0x66`/`0x67` prefixes, has no REX outside 64-bit, supports 16-bit
  ModRM addressing (`[bx+si]`, `[bp+di+disp]` …), the one-byte `inc`/`dec` forms in 16/32-bit modes,
  far `jmp`/`call` `seg:off` and `ljmp` through memory, `lgdt`/`lidt` with 16/32-bit memory operands,
  control-register and segment moves, `int imm8`, and `rel16` branches in 16-bit mode.
- The verifier rule: a non-`@naked` function may use only `.code64`.
- ObjModel relocation kinds `Abs16`, `Abs32` (zero-extended), `Rel8` and `Rel16`, used for
  references from 16/32-bit code to labels in other sections or functions. `--format bin` resolves
  them against the final VMAs. The COFF writer rejects `Abs16`/`Rel16` with
  `AX_LINK_RELOC_UNREPRESENTABLE` (span on the asm statement). Out-of-range values give a link
  diagnostic, never silent truncation.
- The `--format bin` boot-image layout rule from SPEC-92 (lowest pinned VMA = file offset 0, gaps
  zero-filled), if T528 does not already implement it exactly.

## Acceptance
- [ ] `tests/encode/inline_asm_modes`: a corpus of `.code16` and `.code32` instructions (at least the
      ones a boot sector and a long-mode transition use, plus each prefix/ModRM case) is
      byte-identical to GNU `as --32` with `.code16`/`.code32` in WSL.
- [ ] `tests/link/boot_relocs`: a `--format bin` image with `@at(0x7C00)` 16-bit code that refers to a
      GDT descriptor at another pinned address has the expected bytes at the expected file offsets
      (golden compared with `cmp`). The same program linked as COFF gives
      `AX_LINK_RELOC_UNREPRESENTABLE`.
- [ ] `tests/ui/inline_asm_modes`: `.code16` in a non-`@naked` function and an unknown mode give
      their diagnostics.
- [ ] Full task gate in the snapshot (`axiomc2.exe`).
- [ ] Report `_workspaces/reports/T699d-report.md` with exact `## Files changed`.

## Out of scope
- Compiling Axiom (non-asm) code for 16/32-bit mode (ADR-0057 D4, Revisit). `sym`/`const` operands
  and the QEMU boot test (T699e). Editing `docs/` or `bootstrap/axiom0/`.

## Notes
- Phase P16, epic E16.14 (ADR-0057). Build and test in `build-snap-T699d`.

## Log
- 2026-12-08 created by architect (plan-bootloader, ADR-0057)
