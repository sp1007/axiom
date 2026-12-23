---
id: T651
title: E16.9 — `std.sys.linux`: heap, io, fs, process and time providers over raw syscalls
phase: P16-targets-platforms
owner: axiom-stdlib
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T650]
priority: 12
status: done
attempts: 1
paths: [std/sys/linux, compiler/target/x64/encode.ax, tests/run/linux_sys, tests/encode/syscall_asm, tests/encode/axiom/gnu_as_vectors.ax]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md, spec/decisions/ADR-0068-linux-host-first.md, spec/SPEC-04-core-extensibility.md]
covers: [REQ-TGT-096, REQ-TGT-097, REQ-TGT-098, REQ-TGT-099, REQ-TGT-100, REQ-OWNER-015]
timeout_min: 300
started: 2026-12-23 12:09:06
finished: 2026-12-23 20:24:37
---
# T651 — E16.9 — `std.sys.linux`: heap, io, fs, process and time providers over raw syscalls

## Goal
The host functions that std, the tools and the compiler use exist for Linux x86-64. New std modules; T651b selects them for `--target x86_64-linux`.

## Scope
- Add the instruction `syscall` (`0F 05`) to the `unsafe asm` line assembler in `encode.ax`. Today an unknown mnemonic produces no bytes and no error; check the emitted bytes in a test.
- `std/sys/linux/syscall.ax`: `syscall0..syscall6` returning the raw result; clobbers `rcx`, `r11`, memory. Error mapping of `AXS-ELFS-041` in one function; `EINTR` retry.
- `heap.ax` (`AXS-ELFS-042` with its amendment: zero-filled memory, `heap_stats`, large blocks returned to the kernel), `io.ax` (`-043`), `process.ax` (`-044`, with `static mut __ax_linux_stack0: usize`), `fs.ax` (`-045`), `time.ax` (`-046`). Function names, parameters and results are those of `std/sys/windows/*`.
- The allocator must be correct with several threads later (T651j): keep its state in one place and document what T651j has to protect.

## Acceptance
- [ ] Programs that call the provider functions directly run in WSL and check results by value: alloc / realloc (grow, shrink, across size classes, alignment 1 to 4096) / free with content checks and zero-fill checks after reuse; a stress test with a fixed pseudo-random sequence; memory given back after free of large blocks (read `/proc/self/status`).
- [ ] Files: create, append, truncate, read past the end, large write through a pipe with short writes, size, directory listing (many entries, long names, Vietnamese names), remove, mkdir, every error kind.
- [ ] Arguments, environment (empty value, missing name, too small buffer), `exe_path`, exit code, monotonic clock.
- [ ] `tests/encode/syscall_asm` compares the bytes of `syscall` with GNU `as`.
- [ ] The tests skip with a clear reason when WSL is absent.
- [ ] Task gate passes; build warning-free; archcheck clean; report `_workspaces/reports/T651-report.md` with exact `## Files changed`.

## Out of scope
- Driver selection (T651b); new host functions (T651e); threads, futex, thread-local data (T651j); fibers (T651k); `aio_*` (T941).
- Editing `docs/` or `bootstrap/axiom0/`.

## Notes
- Experiment recipe (ADR-0068 Context): `axiomc build x.ax --emit=obj`, `objcopy -I pe-x86-64 -O elf64-x86-64`, subtract 4 from every `R_X86_64_PC32` addend, `ld` with a small assembly start file. It lets this task test real programs on Ubuntu before the driver is wired. The start file stores `rsp` in `__ax_linux_stack0`.
- Run Linux programs from Windows with `wsl.exe -d <distro> --exec <path>`, never `wsl.exe -- bash -c` (it expands `$` twice). Do not install packages in WSL: it has binutils and python3, but no gcc and no `python` command.
- axiomc never compiles this directory with axiom0, so newer language features are allowed here.

## Log
- 2026-11-03 08:35:00 created by T216 (P16 phase planning)
- 2026-12-23 rescoped (providers only; T313 and T066 removed; driver part moved to T651b, runner to T651c, threads to T651j) by architect (plan-linux-host-1223, ADR-0068)
- 2026-12-23 12:09:06 started (attempt 1) T651-impl
- 2026-12-23 orchestrator: paths += tests/encode/axiom/gnu_as_vectors.ax (verbatim copy of encode.ax, made by tools/gen_encode_tests.py)
- 2026-12-23 20:24:37 accepted by QA -> done
