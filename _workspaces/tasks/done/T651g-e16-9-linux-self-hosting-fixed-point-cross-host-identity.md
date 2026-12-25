---
id: T651g
title: E16.9 — axiomc compiles itself on Linux; output identical to the Windows-hosted compiler
phase: P16-targets-platforms
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T651f, T651a]
priority: 12
status: done
attempts: 1
paths: [compiler/elf, compiler/driver/target_linux.ax, std/sys/linux, tests/perf/memory/stage1_stubs.txt, tools/bootstrap.py, tools/build_axiomc.py, tests/build_native/linux_host]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md, spec/decisions/ADR-0068-linux-host-first.md]
covers: [REQ-OWNER-015, REQ-TGT-106]
timeout_min: 300
started: 2026-12-26 02:23:34
finished: 2026-12-26 05:46:59
---
# T651g — E16.9 — axiomc compiles itself on Linux; output identical to the Windows-hosted compiler

## Goal
`AXS-ELFS-061` and `-062`: a Linux-hosted compiler that reproduces itself and agrees byte for byte with the Windows-hosted one.

## Scope
- Cross-build the compiler on Windows, copy it to the WSL file system with the sources, and run seed -> A -> B -> C there with `tools/build_axiomc.py`.
- Find and remove every difference: file order from directory listing, path form in artifacts and diagnostics, uninitialised memory, addresses used as keys, environment.
- Compare on both hosts: `B` (Linux) with `axiomc2 --target x86_64-linux` (Windows), and `axiomc2 --target x86_64-windows` made on Linux with the Windows `axiomc2`.
- Measure time and peak memory on Linux against the budgets of REQ-OWNER-012; use `--low-memory` where the machine has little memory (WSL has 7 GB).

## Acceptance
- [ ] In WSL: B = C, for `-O1` (default). (`--low-memory` moved to T651q on 2026-12-26: it needs a change of that mode's design, not of the Linux host.)
- [ ] The two cross-host comparisons are byte-identical for the compiler and for at least 30 programs of `tests/smoke.list` (objects, images, JSON diagnostics, MIR dumps).
- [ ] The test `tests/build_native/linux_host` repeats the small comparison and skips without WSL; the full fixed point is a command written in the report and in the test header.
- [ ] Peak memory and wall time on Linux are in the report.
- [ ] Task gate passes; build warning-free; archcheck clean; report `_workspaces/reports/T651g-report.md` with exact `## Files changed`.

## Out of scope
- Publishing the seed (T651h). Running the whole suite on Linux (T651i).
- Editing `docs/` or `bootstrap/axiom0/`.

## Notes
- Run Linux programs from Windows with `wsl.exe -d <distro> --exec <path>`, never `wsl.exe -- bash -c` (it expands `$` twice). Do not install packages in WSL: it has binutils and python3, but no gcc and no `python` command.
- A cause outside the listed paths: report it with a minimal program; do not patch around it in the driver. The architect or orchestrator adds the file.
- Work in the WSL file system, not in `/mnt/d` (much slower).

## Log
- 2026-12-23 created by architect (plan-linux-host-1223, ADR-0068)
- 2026-12-26 02:23:34 started (attempt 1) T651g-impl
- 2026-12-26 orchestrator: gate_model opus -> sonnet (the change set has no product change, only a test; the proof is a script)
- 2026-12-26 05:46:59 accepted by QA -> done
