---
id: T699e
title: E16.14 — unsafe asm sym()/const() operands and BIOS real-mode → long-mode boot test under QEMU
phase: P16-targets-platforms
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T313, T528, T699b, T699d]
priority: 143
status: todo
attempts: 0
timeout_min: 240
paths: [compiler/syntax, compiler/hir, compiler/resolve, compiler/mir, compiler/lir, compiler/verify/verifier.ax, compiler/target/x64/asm.ax, compiler/target/x64/isel.ax, compiler/types/typeck.ax, compiler/types/check, compiler/interp/interp.ax, compiler/interp/exec, compiler/diag/code.ax, tests/run/inline_asm_sym, tests/ui/inline_asm_sym, tests/boot/bios_longmode]
spec: [spec/SPEC-92-boot-kernel-capability.md, spec/SPEC-50-unsafe-ub-ffi.md, spec/SPEC-52-freestanding-runtime-composition.md, spec/decisions/ADR-0057-boot-kernel-capability-primitives.md]
covers: [REQ-OWNER-011, REQ-OWNER-010]
---
# T699e — E16.14 — `sym()`/`const()` asm operands and the BIOS boot proof

## Goal
Asm templates can name Axiom items and constants (`sym(path.to.item)`, `const(expr)`, used as
`{0}`, `{1}` …). A legacy-BIOS boot image built only by axiomc goes from real mode to long mode and
runs ordinary Axiom code under QEMU.

## Scope
- Syntax, resolution, type check, HIR → MIR → LIR → x64 for `sym(path)` (any fn or static; the
  result is a relocation of the width the instruction needs, in any mode) and `const(expr)` (a
  compile-time integer that must fit the operand). These are the only operands allowed in `@naked`
  functions. The interpreter keeps trapping with `AX_VERIFY_INLINE_ASM_IN_ORACLE`.
- Diagnostics: unresolved path, a `const` that is not compile-time or does not fit, register
  operands in `@naked`, and a `{N}` placeholder out of range.
- `tests/boot/bios_longmode`, a `--profile freestanding --format bin` image (default x64 target,
  the T528 flat binary; `x86_64-none` comes later in T699g and is not needed):
  - `@at(0x7C00)` `@naked` `.code16` stage that sets the segments and stack, loads the following
    sectors with `int 0x13` AH=0x42, enables A20, loads a GDT (`sym`), and enters protected mode;
  - a `.code32` stage that sets up PAE identity paging, sets `EFER.LME` and `CR0.PG`, and far-jumps
    to 64-bit code;
  - an ordinary Axiom `fn` that writes the UTF-8 bytes of `Xin chào thế giới\n` to port 0xE9 from a
    `static` string, then writes 0x10 to port 0xF4;
  - the `0x55AA` signature as a `@at(0x7DFE) @used static`.

## Acceptance
- [ ] `tests/run/inline_asm_sym` (native, hosted): `sym` of a fn and of a static, and a `const` used
      as an immediate, give the expected stdout and exit code.
- [ ] `tests/ui/inline_asm_sym`: every diagnostic above has a negative test.
- [ ] `tests/boot/bios_longmode` (`// test: boot`, `boot: bios`): debugcon is exactly the UTF-8 bytes of
      `Xin chào thế giới\n`, the exit value is 0x10, and the first 512 bytes end in `55 AA`. Mutating
      the expected text makes the test FAIL.
- [ ] Full task gate in the snapshot (`axiomc2.exe`).
- [ ] Report `_workspaces/reports/T699e-report.md` with exact `## Files changed`.

## Out of scope
- A reusable BIOS loader library (dropped, ADR-0057 D10). UEFI (T699f). Editing `docs/` or
  `bootstrap/axiom0/`.

## Notes
- Phase P16, epic E16.14 (ADR-0057). Monolith lock rule (ADR-0054): `typeck.ax` also implies
  `compiler/types/check`, `interp.ax` implies `compiler/interp/exec`; both are in `paths`.
- Build and test in `build-snap-T699e`.

## Log
- 2026-12-08 created by architect (plan-bootloader, ADR-0057)
