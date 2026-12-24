---
id: T651b
title: E16.9 — `axiomc build --target x86_64-linux` makes static Linux programs with std (milestone M1)
phase: P16-targets-platforms
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T066b, T651, T528a, T558b, T558k]
priority: 10
status: done
attempts: 1
paths: [compiler/driver/target_linux.ax, compiler/driver/pipeline.ax, compiler/driver/opts.ax, compiler/driver/mod.ax, compiler/backend/session.ax, tests/selfhost/driver, tests/selfhost/obj_link_driver, tests/run/linux_x64, tests/ui/linux_target, compiler/diag/code.ax, spec/SPEC-80-linux-x86-64-elf-static.md]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md, spec/decisions/ADR-0068-linux-host-first.md]
covers: [REQ-OWNER-015, REQ-OWNER-014, REQ-TGT-105]
timeout_min: 300
started: 2026-12-24 12:26:43
finished: 2026-12-25 05:17:50
---
# T651b — E16.9 — `axiomc build --target x86_64-linux` makes static Linux programs with std (milestone M1)

## Goal
A programmer on Windows builds a Linux program with one option and runs it on Ubuntu.

## Scope
- Target names and the unknown-target message of `AXS-ELFS-059` (the default target stays as it is here; T651f changes it). Pass a small target record instead of comparing strings in many places.
- Provider choice by target (`AXS-ELFS-057`): the prefix `std.sys.windows.` in `pipe_std_lits` and the checks around `pipe_add_host_providers` / `pipe_link_host_providers`.
- Every link path (single object, multi-module, `--low-memory`, freestanding `@entry`) calls `compiler.elf` for Linux. Put new code in `target_linux.ax`; keep the edits in `pipeline.ax` small.
- No `KERNEL32.dll$` name and no kernel32 helper reaches a Linux image. Everything of `AXS-ELFS-058` is rejected with `AX_TARGET_UNSUPPORTED_OP` before code generation, naming the feature, the place and what to do. An unused import of `std.thread` alone is not an error.
- Default output names (`AXS-ELFS-035`), target name in JSON output, target in cache keys and fingerprints (a cached Windows object must never enter a Linux image, and the reverse).
- Add the new modules to the module lists of `gen_driver_tests.py` / `gen_obj_link_driver_tests.py`.

## Acceptance
- [ ] In WSL with exact stdout and exit code, at `-O0` and `-O1`: `Xin chào thế giới`; `Vec`, `String`, `HashMap`, formatting, `Str`/`char`; files and directories; arguments, environment, exit code; clock; float, i128, SSE and AVX2 code; panic text and code 101; a multi-module program; a workspace program; `--low-memory`; `examples/wc`, `examples/grep`, `examples/json_fmt`.
- [ ] The multi-module and `--low-memory` files are byte-identical to the normal one (`AXS-ELFS-056`); two builds are identical.
- [ ] One negative test per entry of `AXS-ELFS-058`, and for an unknown target name.
- [ ] Windows programs are byte-identical to those before this task; the axiomc fixed point holds; memory budgets hold (`tools/memgate.py`).
- [ ] Task gate passes; build warning-free; archcheck clean; report `_workspaces/reports/T651b-report.md` with exact `## Files changed`.

## Out of scope
- SysV and foreign inputs (T066), the default target and the compiler's own kernel32 calls (T651f), threads (T651j).
- Editing `docs/` or `bootstrap/axiom0/`.

## Notes
- Milestone M1. If the task grows too large, finish the single-object path and report the rest as `T651b` follow-ups instead of leaving a path that silently writes a PE file.
- Run Linux programs from Windows with `wsl.exe -d <distro> --exec <path>`, never `wsl.exe -- bash -c` (it expands `$` twice). Do not install packages in WSL: it has binutils and python3, but no gcc and no `python` command.

## Log
- 2026-12-23 created by architect (plan-linux-host-1223, ADR-0068)
- 2026-12-24 architect (unblock-T558a cycle 2): depends T558a -> T558k (its only lines in `pipeline.ax`); priority 10, so that this task takes the file before T591, T558j and T799b
- 2026-12-24 12:26:43 started (attempt 1) T651b-impl
- 2026-12-24 started --force while T651e holds compiler/lir/builder.ax: that file only after T651e is accepted (orchestrator)
- 2026-12-24 orchestrator, fix round 1 (F1 to F7 in T651b-qa.md). Decisions: (F1) for a non-naked `@entry` function the compiler emits a small entry stub as `e_entry`: it aligns the stack as after a call, calls the function, and ends the process with the
  returned value (0 for no value) when the function returns; a `@naked @entry` function is bound directly. Amend AXS-ELFS-004 and AXS-ELFS-038 accordingly. (F2) refuse the stack protector with AX_TARGET_UNSUPPORTED_OP now; a Linux canary is a later task.
  (F3) the runtime's exit call gets a name that a program cannot define. (F4) support `--format bin` if it is only the order of branches, otherwise refuse it.
- 2026-12-25 05:17:50 accepted by QA -> done
