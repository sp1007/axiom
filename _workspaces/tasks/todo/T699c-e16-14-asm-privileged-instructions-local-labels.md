---
id: T699c
title: E16.14 — unsafe asm: privileged/system instruction coverage and local labels (x86-64)
phase: P16-targets-platforms
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T313, T534, T699a, T534a]
priority: 141
status: todo
attempts: 0
paths: [compiler/target/x64/asm.ax, compiler/target/x64/encode.ax, compiler/target/x64/mod.ax, compiler/diag/code.ax, tools/gen_encode_tests.py, tests/encode/axiom/gnu_as_vectors.ax, tests/encode/inline_asm_sys, tests/run/inline_asm_sys, tests/ui/inline_asm_sys]
spec: [spec/SPEC-92-boot-kernel-capability.md, spec/SPEC-50-unsafe-ub-ffi.md, spec/decisions/ADR-0057-boot-kernel-capability-primitives.md]
covers: [REQ-OWNER-011]
---
# T699c — E16.14 — unsafe asm: privileged/system instructions and local labels

## Goal
`unsafe asm(...)` assembles every instruction a bootloader or kernel needs (ADR-0057 D5), so
privileged operations need no compiler intrinsics. Branches to local labels work inside one asm
statement.

## Scope
- Move the T534 line assembler (`x64_encode_inline_asm*`, ~330 lines in `encode.ax`) into the new
  module `compiler/target/x64/asm.ax` without changing behaviour; `encode.ax` keeps the low-level
  emitters.
- Add the ADR-0057 D5 / SPEC-92 instruction list in 64-bit mode: `cli`, `sti`, `hlt`, `lgdt`,
  `lidt`, `ltr`, `sgdt`, `sidt`; `mov` to/from `cr0`/`cr2`/`cr3`/`cr4`/`cr8` and to/from segment
  registers; `rdmsr`, `wrmsr`, `invlpg`, `in`/`out` (imm8 and `dx`, 8/16/32-bit), `swapgs`,
  `syscall`, `sysretq`, `iretq`, `int imm8`, `rep movsb`/`stosb`/`stosq`, `lodsb`, `wbinvd`,
  `xgetbv`, `rdrand`, `retfq`/`lretq`, `push imm`, and the memory operand forms these need
  (`[reg]`, `[reg+disp]`, `[rip+disp]`).
- Local labels `name:` scoped to one asm statement; `jmp`/`jcc`/`call`/`loop`/`jrcxz` to them with
  automatic rel8/rel32 selection (deterministic, iterated to a fixed point). Diagnostics for an
  undefined label, a duplicate label and an unknown mnemonic, with spans into the template string.

## Acceptance
- [ ] `tests/encode/inline_asm_sys`: every new mnemonic and form is byte-identical to GNU `as`
      (`--64 -msyntax=intel -mnaked-reg`, in WSL) via the generated vectors in
      `tests/encode/axiom/gnu_as_vectors.ax`. This includes forward and backward rel8/rel32 branches.
- [ ] `tests/run/inline_asm_sys` (native, user mode): loops with labels, `rdrand` with carry check,
      `xgetbv` (if OSXSAVE) and `rep movsb`/`stosb` produce the expected stdout and exit code (no
      `assert`-only tests).
- [ ] `tests/ui/inline_asm_sys`: undefined label, duplicate label and unknown mnemonic give their
      diagnostics.
- [ ] Existing `tests/run/inline_asm` and `tests/encode` still pass; full task gate in the snapshot
      (`axiomc2.exe`).
- [ ] Report `_workspaces/reports/T699c-report.md` with exact `## Files changed`.

## Out of scope
- `.code16`/`.code32` modes and 16-bit relocations (T699d); `sym`/`const` operands (T699e). Executing
  privileged instructions (first done under QEMU in T699f/T699h). Editing `docs/` or
  `bootstrap/axiom0/`.

## Notes
- Phase P16, epic E16.14 (ADR-0057). `bootstrap/axiom0` is frozen; all code is in `compiler/`.
- Build and test in the task snapshot (`python tools/build_axiomc.py --out build-snap-T699c/build`).

## Log
- 2026-12-08 created by architect (plan-bootloader, ADR-0057)
- 2026-12-25 architect (arch-findings-1225): depends += T534a: unknown mnemonics and bad operands are errors there already; this task adds instructions, labels and finer codes
