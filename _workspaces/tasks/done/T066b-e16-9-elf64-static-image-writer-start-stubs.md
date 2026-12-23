---
id: T066b
title: E16.9 — Static ELF64 image writer, `_start` and runtime stubs in `compiler/elf`
phase: P16-targets-platforms
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T650]
priority: 12
status: done
attempts: 1
paths: [compiler/elf/mod.ax, compiler/elf/image.ax, compiler/elf/start.ax, compiler/README.md, tests/link/elf_image]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md, spec/decisions/ADR-0068-linux-host-first.md]
covers: [REQ-OWNER-015, REQ-TGT-059, REQ-TGT-104]
timeout_min: 300
started: 2026-12-23 12:09:05
finished: 2026-12-23 14:37:51
---
# T066b — E16.9 — Static ELF64 image writer, `_start` and runtime stubs in `compiler/elf`

## Goal
Turn a loaded `LinkerContext` into a static Linux x86-64 executable. This is a new module; nothing calls it in the driver yet (T651b does).

## Scope
- `compiler/elf/image.ax`: layout, program headers, section headers and symbol table, relocation application, `AXS-ELFS-009`, `-030..032`, `-034`, `-036`, `-037`, `-039`, `-056`. Input is the `LinkerContext` of `compiler/link` after `linker_load_objmodel` / `linker_load_coff_object`. Use its public functions; do not edit `compiler/link` or `compiler/obj` (a running task owns them) and do not copy the loader.
- Map `.rdata` to `.rodata`; drop `.axmeta` and other non-allocated input sections; keep `.data`/`.bss` split; undefined symbols, range overflow and a too large image give the diagnostics of SPEC-80 §6.
- `compiler/elf/start.ax`: `_start` (`AXS-ELFS-033`, `-054`) and the stubs of `AXS-ELFS-055` as commented byte tables or through the encoder, with the assembly in comments.
- Entry point: `_start` for hosted, the `@entry` symbol for freestanding.
- Writing the file sets mode 0755 only on a Linux host; the bytes do not depend on the host.

## Acceptance
- [ ] A probe program (pattern of `tests/run/opt_pgo_gc/*_probe.ax.in`) imports `compiler.elf.*`, reads COFF objects made by `axiomc build --emit=obj`, and writes ELF files. They run in WSL with exact stdout bytes and exit code: `Xin chào thế giới`, more than 4 arguments, `.data` and `.bss` statics, a deep recursion that needs more than 8 MiB of stack, a panic (exit 101, same text as on Windows), a non-zero exit code.
- [ ] `readelf -hlS` reports no warning; no segment is writable and executable; stack is not executable; two writes give identical bytes; the same program linked from one object and from several objects runs the same.
- [ ] Negative: undefined symbol, duplicate symbol, relocation out of range.
- [ ] The tests skip with a clear reason when WSL is absent (structure checks still run).
- [ ] Task gate passes; build warning-free; archcheck clean; report `_workspaces/reports/T066b-report.md` with exact `## Files changed`.

## Out of scope
- ELF object files and archives (T066c), driver options (T651b), std providers (T651), TLS (T651j).
- Editing `docs/` or `bootstrap/axiom0/`.

## Notes
- Experiment recipe (ADR-0068 Context): `axiomc build x.ax --emit=obj`, `objcopy -I pe-x86-64 -O elf64-x86-64`, subtract 4 from every `R_X86_64_PC32` addend, `ld` with a small assembly start file. It lets this task test real programs on Ubuntu before the driver is wired.
- Run Linux programs from Windows with `wsl.exe -d <distro> --exec <path>`, never `wsl.exe -- bash -c` (it expands `$` twice). Do not install packages in WSL: it has binutils and python3, but no gcc and no `python` command.
- The image keeps the register convention of the input objects (ADR-0068 D2): `ax_main` and the stubs use `rcx`, `rdx`, 32-byte home area; `rdi`, `rsi` are callee-saved.
- Relocation addends: COFF `REL32` stores the addend in the field and is relative to the end of the field; `linker_compute_reloc_patch` already implements this.

## Log
- 2026-12-23 created by architect (plan-linux-host-1223, ADR-0068)
- 2026-12-23 12:09:05 started (attempt 1) T066b-impl
- 2026-12-23 14:37:51 accepted by QA -> done
