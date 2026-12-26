---
id: T651n
title: E16.9 — Windows: a program function named like a runtime symbol works; a vector lane out of bounds is an ordinary panic
phase: P16-targets-platforms
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T651f, T799l]
priority: 11
status: done
attempts: 1
paths: [compiler/driver/pipeline.ax, compiler/driver/target_linux.ax, compiler/target/x64/frame.ax, compiler/mir/builder.ax, compiler/lir/builder.ax, compiler/link, compiler/elf, tests/run/runtime_names, tests/run/simd_lane_panic]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md, spec/SPEC-54-panic-unwinding.md, spec/SPEC-42-simd.md]
covers: [REQ-OWNER-014]
started: 2026-12-26 13:44:14
finished: 2026-12-26 16:15:57
---
# T651n — E16.9 — Windows: a program function named like a runtime symbol works; a vector lane out of bounds is an ordinary panic

## Goal
Programs may use any name. Reproduced on Windows, 2026-12-25 (the interpreter is right in every case):

| Program function | Native result |
|---|---|
| `axiom_panic` | builds; a later panic calls the program's function and ends with 0xC0000005 |
| `__ax_host_print` | builds; `print("hi ")` calls the program's function: the text is missing, no error |
| `__ax_host_print_int` | builds; `print_int` prints nothing |
| `ax_main` | `AX_LINK_DUPLICATE_SYMBOL` |

Linux renames them already (`linux_rename_reserved` and `lx_reserved_name` in `compiler/driver/target_linux.ax`, T651b).

Second fault with the same root (the back end writes a runtime name into the code): a vector lane out of bounds (`simd_extract(v, i)`) calls `ExitProcess(101)` (`frame.ax`, two places). `catch_unwind` does not catch it, not even with `--panic unwind`;
the same error on an array is caught. Linux rewrites the call to `exit_group` when it prepares the object.

## Scope
- One function for all targets renames the program's own items that carry a runtime name, before MIR is built; the set of names depends on the target. Items that ask for the very symbol (`@no_mangle`, `@export`, `@panic_handler`) keep it, as on Linux; what
  happens then is an error with a clear text or the documented override, never a silent exchange.
- Collect the Windows set from the source (every name that `compiler/link/import.ax`, `linker.ax`, the back end and `pipeline.ax` look up by name), not from this table. Also statics, `extern` declarations, functions in other modules of the
  program, `.obj`, `.lib` and `.dll` output.
- Diagnostics, backtraces and `.map` show the name the programmer wrote.
- The lane check calls the same panic path as an array index: same message, exit code 101 without a handler, caught by `catch_unwind` with `--panic unwind`, destructors run. Windows and Linux; then the `ExitProcess` rewrite in `target_linux.ax` goes away.

## Acceptance
- [ ] `tests/run/runtime_names` (interp, native, native-O1; exact stdout and exit code): each name of the collected set as a function that is called, together with `print`, `print_int`, an allocation and a panic at the end. All fail or print the wrong text today.
- [ ] The same programs for `--target x86_64-linux` in WSL.
- [ ] `tests/run/simd_lane_panic`: extract and insert, lane index at run time, without a handler and inside `catch_unwind` with a droppable value.
- [ ] `FIXED-POINT (O1) OK`; the task gate passes; report `_workspaces/reports/T651n-report.md` with exact `## Files changed`.

## Out of scope
- `docs/`, `bootstrap/axiom0/`. A new module for the shared function: keep it in an existing file, the bundle lists need no change then.

## Notes
- Programs: `_workspaces/parked/arch-findings-1225/panicname.ax`, `mainname.ax`, `name_host_print.ax`, `simd.ax`. Harmless today: `memcpy`, `memset`, `_start`, `mainCRTStartup`, `ExitProcess`, `WriteFile`, `HeapAlloc`, `_tls_index`, `__chkstk`, `__ax_panic_hook`.

## Log
- 2026-12-25 created by architect (arch-findings-1225; found by the check of T651b, two more names found while reproducing; the lane panic by the check of T799m)
- 2026-12-26 13:44:14 started (attempt 1) T651n-impl
- 2026-12-26 16:15:57 accepted by QA -> done
