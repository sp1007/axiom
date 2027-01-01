---
id: T659a
title: E16.2 — PIE and shared objects: lost libc output, unchecked symbols and libraries
phase: P16-targets-platforms
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T659, T660]
priority: 0
status: done
attempts: 1
paths: [compiler/link/elf_dyn, compiler/driver/target_linux.ax, compiler/elf/start.ax, tests/run/linux_dyn, tests/conformance/p16/e16_2_linux_elf_dyn]
spec: [spec/SPEC-82-linux-elf-dynamic.md]
covers: []
started: 2027-01-01 01:06:54
finished: 2027-01-01 03:14:16
---
# T659a — E16.2 — PIE and shared objects: lost libc output, unchecked symbols and libraries

## Goal
A PIE that uses libc loses no output, and a wrong symbol or library name is an error of the build, as it is in a static link.

## Context
Found in the review of T659 (`27a6159f`). Right already: `dlopen` + `dlsym` from a C program, eager and lazy calls, the exit code.

1. **Output of `puts` is lost when stdout is a pipe or a file.** `_start` ends with the `exit_group` system call, so libc never
   flushes its buffers. With `puts("from-puts")` and `print("from-print\n")`, `./prog | od -c` shows only `from-print`; the exit
   code is still right. `linux_dyn_oracle.py` prints `hello` both ways and looks for `hello`, so it cannot see this; `libc_interop.py` of T660 writes `libc-ok`
   with `puts` and only looks for `interop-ok`. When libc is
   linked, start through `__libc_start_main` or leave through libc's `exit` (constructors, `atexit`, flush).
2. **An undefined symbol is not reported.** `fn greet_ad` instead of `greet_add` links without a word with `--pie -L . -lgreet`
   and stops at run time with `symbol lookup error` (exit 127). A static link reports `AX_LINK_UNDEFINED_SYMBOL`. Read the
   `.dynsym` of the libraries named with `-l`; what none of them defines is an error for a PIE.
3. **`-l<name>` is never looked up.** In `target_linux.ax` the search loop sets `so_found = true` without opening a file (the
   comment says the step is skipped). `-lnosuch` builds, and `-lst` with only `libst.a` in the `-L` folder becomes
   `DT_NEEDED libst.so` instead of linking the archive. Look for `lib<name>.so`, then `lib<name>.a`, else an error.
4. **A relative reference to an imported symbol always goes to its PLT entry**, also for data of the library (`environ`,
   `stdout` from a C object): the program would read machine code. Use the symbol type of point 2: a GOT load where the
   instruction allows it, otherwise an error.
5. **A shared object exports every global**, not the `@export` ones, because the export list was dropped earlier on the Linux
   path. Keep the list and export from it.
6. `@thread_local` in a PIE is refused with "TLS SECREL not supported in ET_DYN link yet": name the source variable and say
   what to do, or support it.

## Acceptance
- [ ] The oracle uses different texts for `puts` and `print`, compares the whole stdout through a pipe (also in `libc_interop.py`), and covers points 1 to 5
      (a typo, a missing library, an archive only, a data symbol, `readelf --dyn-syms` of a library with a non-exported
      function). Each new check is shown to fail before its fix.
- [ ] Report `_workspaces/reports/T659a-report.md` with exact `## Files changed`.

## Out of scope
- Editing `docs/` or `bootstrap/axiom0/`.

## Log
- 2027-01-01 created by the review of Claude
- 2027-01-01 01:06:54 started (attempt 1) T659a-impl
- 2027-01-01 03:14:16 accepted by QA -> done
