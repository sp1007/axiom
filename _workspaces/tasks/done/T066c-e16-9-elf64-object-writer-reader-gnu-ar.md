---
id: T066c
title: E16.9 — ELF64 relocatable object writer/reader and GNU `ar` archives
phase: P16-targets-platforms
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T650]
priority: 94
status: done
attempts: 1
paths: [compiler/elf/object.ax, compiler/elf/archive.ax, tests/obj/elf_object]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md, spec/decisions/ADR-0068-linux-host-first.md]
covers: [REQ-TGT-060, REQ-TGT-101, REQ-TGT-103, REQ-TGT-104]
started: 2026-12-27 08:14:21
finished: 2026-12-27 09:05:27
---
# T066c — E16.9 — ELF64 relocatable object writer/reader and GNU `ar` archives

## Goal
Write and read `.o` (`ET_REL`) and `.a` files as SPEC-80 §3 defines them. New modules only; T066 connects them to the driver.

## Scope
- `object.ax`: `ObjModel` to ELF64 `.o` and back (`AXS-ELFS-021..026`, `-028`), including `SHN_ABS`, COMDAT groups, `.axmeta` as non-allocated section.
- `archive.ax`: deterministic GNU `ar` writer and reader (`AXS-ELFS-029`).

## Acceptance
- [ ] Round trip of objects of real programs; `readelf -a`, `nm`, `objdump -dr` read them without warnings; a program linked by GNU `ld` from the emitted `.o` files plus the start file of the ADR-0068 experiment runs in WSL.
- [ ] Reads objects made by GNU `as` (and by `clang --target=x86_64-linux-gnu -c` where clang exists).
- [ ] Negative: truncated, wrong class, wrong machine, corrupt archive header.
- [ ] Task gate passes; build warning-free; archcheck clean; report `_workspaces/reports/T066c-report.md` with exact `## Files changed`.

## Out of scope
- Driver wiring and linking of foreign objects (T066). Dynamic sections (T658).
- Editing `docs/` or `bootstrap/axiom0/`.

## Notes
- Experiment recipe (ADR-0068 Context): `axiomc build x.ax --emit=obj`, `objcopy -I pe-x86-64 -O elf64-x86-64`, subtract 4 from every `R_X86_64_PC32` addend, `ld` with a small assembly start file. It lets this task test real programs on Ubuntu before the driver is wired.
- Run Linux programs from Windows with `wsl.exe -d <distro> --exec <path>`, never `wsl.exe -- bash -c` (it expands `$` twice). Do not install packages in WSL: it has binutils and python3, but no gcc and no `python` command.

## Log
- 2026-12-23 created by architect (plan-linux-host-1223, ADR-0068)
- 2026-12-27 08:14:21 started (attempt 1) T066c-impl
- 2026-12-27 09:05:27 accepted by QA -> done
