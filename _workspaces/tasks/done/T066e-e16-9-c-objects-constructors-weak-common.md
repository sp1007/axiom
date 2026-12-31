---
id: T066e
title: E16.9 — C objects: weak and common symbols on Linux, constructors on Windows, output names
phase: P16-targets-platforms
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T066]
priority: 96
status: done
attempts: 1
paths: [compiler/elf/object.ax, compiler/driver/target_linux.ax, compiler/driver/stages/build.ax, compiler/link/linker.ax, tests/run/linux_c_abi, tests/ui/linux_c_abi, tests/link/c_constructors, compiler/driver/opts.ax]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md, spec/SPEC-27-separate-compilation-linker-v2.md]
covers: [REQ-TGT-101]
started: 2026-12-30 10:58:09
finished: 2026-12-30 11:45:13
---
# T066e — E16.9 — C objects: weak and common symbols on Linux, constructors on Windows, output names

## Goal
Ordinary C objects link the way SPEC-80 says, and no C feature is ignored without a message on either target.

## Scope
- Windows target: an object with constructors (`.ctors*`, `.CRT$XC*`, `.CRT$XI*`, `.init_array`) is accepted today and its constructors never run
  (T066-qa.md, Round 2, Notes). Report `AX_LINK_BAD_OBJECT` with the text that T066 uses on Linux.
- Linux target, AXS-ELFS-036: a strong definition overrides a weak one, the first of several weak definitions wins, an undefined weak reference is
  address 0. Today these are `AX_LINK_DUPLICATE_SYMBOL` and `AX_LINK_UNDEFINED_SYMBOL`.
- Linux target: `SHN_COMMON` symbols (`-fcommon`) get zeroed storage with their size and alignment; a real definition wins.
- Link diagnostics (T066-qa.md, Round 3): relocation type 24 (`R_X86_64_PC64`, from `-fprofile-instr-generate` and `-fxray-instrument`) is reported with the
  advice `-mcmodel=small`, which does not help (`compiler/driver/target_linux.ax`); the advice must fit the type or name the flag to remove. A local symbol
  inside a loaded `SHT_NOTE` section gives `AX_LINK_UNDEFINED_SYMBOL` with no name; the message names the symbol (or section and index) and the file.
- AXS-ELFS-035: default names and archive members on Linux are `<stem>.o` and `lib<stem>.a`, not `.obj` and `.lib`.

## Acceptance
- [ ] Objects made by clang for each case, run in WSL at `-O0` and `-O1` with exact values; the same objects linked by GNU `ld` give the same values.
- [ ] The Windows refusal has a test; an unused archive member with a constructor links. Runtime libraries that Axiom links itself still link.
- [ ] Tests for both diagnostics with the exact message text; following the advice makes the relocation case link.
- [ ] Windows output for programs without C objects is byte-identical to HEAD.
- [ ] Task gate passes; archcheck clean; report `_workspaces/reports/T066e-report.md`.

## Out of scope
- Running constructors or ifunc resolvers; C thread-local variables; shared libraries (T659). `docs/`, `bootstrap/axiom0/`.

## Log
- 2026-12-28 created by axiom-architect (unblock-T066; notes of T066-qa.md, rounds 1 and 2)
- 2026-12-28 architect: scope += the two link diagnostics of T066-qa.md, Round 3
- 2026-12-30 10:58:09 started (attempt 1) T066e-impl

- 2026-12-30 architect unblock: paths extended with compiler/driver/opts.ax per QA FAIL (explicit -o renamed).
- 2026-12-30 11:45:13 accepted by QA -> done
