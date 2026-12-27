---
id: T651k
title: E16.9 — Linux fibers and `@at` mapping in hosted programs
phase: P16-targets-platforms
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T651j]
priority: 90
status: done
attempts: 1
paths: [std/sys/linux/fiber.ax, compiler/lir/builder.ax, compiler/driver/target_linux.ax, compiler/driver/pipeline.ax, tests/run/linux_fiber, tests/link/fixed_addr_linux]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md, spec/decisions/ADR-0068-linux-host-first.md, spec/SPEC-34-executors-fibers.md, spec/SPEC-55-fixed-address-declarations.md]
covers: [REQ-OWNER-015]
started: 2026-12-27 21:33:24
finished: 2026-12-28 00:28:43
---
# T651k — E16.9 — Linux fibers and `@at` mapping in hosted programs

## Goal
The remaining hosted features of Windows programs, except asynchronous I/O and unwinding, work on Linux.

## Scope
- `fiber_*` provider (`AXS-ELFS-048`). The context switch saves what the **Axiom convention** calls preserved, which includes `rdi`, `rsi` and `xmm6..xmm15` (ADR-0068 D2), not the shorter SysV list.
- Hosted `@at` items: `mmap` with `MAP_FIXED_NOREPLACE` in place of `VirtualAlloc`/`VirtualQuery`, same diagnostics and same panic text when the address is taken.
- Remove these entries from the rejection list (`AXS-ELFS-058`).

## Acceptance
- [ ] Fiber and executor tests that do not use Windows functions pass with `target: x86_64-linux`, including values kept in every preserved register across a switch.
- [ ] `@at` read, write and address-in-use tests in WSL. Windows output unchanged.
- [ ] Task gate passes; build warning-free; archcheck clean; report `_workspaces/reports/T651k-report.md` with exact `## Files changed`.

## Out of scope
- `aio_*` (T941), unwinding (T709), freestanding placement.
- Editing `docs/` or `bootstrap/axiom0/`.

## Notes
- Run Linux programs from Windows with `wsl.exe -d <distro> --exec <path>`, never `wsl.exe -- bash -c` (it expands `$` twice). Do not install packages in WSL: it has binutils and python3, but no gcc and no `python` command.
- `AXS-ELFS-048` names the SysV register list; the note of ADR-0068 D2 takes precedence.

## Log
- 2026-12-23 created by architect (plan-linux-host-1223, ADR-0068)
- 2026-12-27 21:33:24 started (attempt 1) T651k-impl
- 2026-12-28 00:28:43 accepted by QA -> done
