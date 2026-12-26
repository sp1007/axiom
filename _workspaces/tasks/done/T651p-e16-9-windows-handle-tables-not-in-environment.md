---
id: T651p
title: E16.9 — Windows std keeps its file tables in the program, not as an address in the environment (`AX_FT`, `AX_DT`)
phase: P16-targets-platforms
owner: axiom-stdlib
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T651e]
priority: 11
status: done
attempts: 1
paths: [std/sys/windows/io.ax, std/sys/windows/fs.ax, std/sys/windows/self_process.ax, tests/std/handle_tables]
spec: [spec/SPEC-04-core-extensibility.md]
covers: [REQ-OWNER-015]
started: 2026-12-25 21:56:59
finished: 2026-12-26 10:49:16
---
# T651p — E16.9 — Windows std keeps its file tables in the program, not as an address in the environment (`AX_FT`, `AX_DT`)

## Goal
An environment variable cannot steer a program's memory accesses. `get_file_table` (`io.ax`) and `get_dir_table` (`fs.ax`) store the address of the table of open files as a hexadecimal text in the environment variable `AX_FT` / `AX_DT`
of the process and read it back at each access. Reproduced 2026-12-25 with `tests/std/fs/qa_binary_file_buf.ax`: with `AX_FT=x` or `AX_DT=x` set by the user the program fails (exit codes 2 and 32 instead of 0, T651e saw 0xC0000005): the text is
used as an address, read and written through. Every child process inherits the address of its parent. Two threads that open their first file at the same moment make two tables.

## Scope
- Keep both tables in static storage of the module. `std.sys.windows` is also compiled by the frozen axiom0 (stage 1): check first which form of a mutable static it accepts there (`static mut`, a static array). If none, look at how `std.core.host` providers
  keep state elsewhere and choose the smallest solution without environment variables; name the reason in the report.
- First use and handle allocation are safe with several threads (atomic claim of a slot).
- `self_process.ax` no longer hides and restores the two variables.
- The number of open files stays at least what it is (253); a full table gives the same error as today.

## Acceptance
- [ ] `tests/std/handle_tables` (interp, native, native-O1): a program that opens, writes, reads, lists a directory; started by a script with `AX_FT` and `AX_DT` set to text, to `1000` and to a valid-looking address: same output, exit code 0. Fails today.
- [ ] 8 threads that open, write and close files at the same time: all contents right, no handle lost (native).
- [ ] `GetEnvironmentVariableW` / `SetEnvironmentVariableW` no longer occur in `io.ax` and `fs.ax`.
- [ ] `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`; the task gate passes; report `_workspaces/reports/T651p-report.md` with exact `## Files changed`.

## Out of scope
- `std/sys/linux`, the limit of 256 handles, `docs/`, `bootstrap/axiom0/`. Copies of the old code inside test sources under `tests/perf` and generated bundles.

## Log
- 2026-12-25 created by architect (arch-findings-1225; found by the check of T651e)
- 2026-12-25 21:56:59 started (attempt 1) T651p-impl
- 2026-12-26 10:49:16 accepted by QA -> done
