---
id: T659c
title: E16.9 — Linux `--low-memory` refuses every multi-module program that uses the heap
phase: P16-targets-platforms
owner: axiom-backend
reviewer: axiom-qa
model: opus
gate_model: opus
depends: []
priority: 0
status: done
attempts: 1
paths: [compiler/driver/stages/build.ax, compiler/driver/target_linux.ax, compiler/elf, tests/build/low_memory, tests/run/low_memory, tests/ci-hosted-linux.list]
spec: [spec/SPEC-76-performance-contract.md, spec/SPEC-80-linux-x86-64-elf-static.md]
covers: [REQ-OWNER-012]
started: 2027-01-01 07:27:05
finished: 2027-01-01 18:05:46
---
# T659c — E16.9 — Linux `--low-memory` refuses every multi-module program that uses the heap

## Goal
A project that builds without `--low-memory` builds with it and behaves the same, on Linux as on Windows.

## Context
Found in the review of T651q (`d8bcd71f` on `muse`), which is NOT imported into `main` until this is repaired. The compiler of
`main` passes all Linux cases below, because `--low-memory` for Linux still takes the single-process path there.

Reproduce: `python _workspaces/reports/T659c/low_memory_matrix.py <axiomc> <work dir>` (three modules; heap, drop, statics,
generics, traits; normal and `--low-memory`, -O0 and -O1). With `d8bcd71f`, the `--low-memory` Linux builds fail, cross from
Windows and with a compiler running on Linux:

1. `plain` (any two units that use `Vec`): `AX_LINK_DUPLICATE_SYMBOL: duplicate symbol: __ax_host_heap_alloc`. Every unit object
   carries a strong copy of the runtime support functions; `lm_elf_weak_syms` marks only names with `$`, `prelude_loaded` and
   `.axmeta` weak entries.
2. `tls` (a `@thread_local` static used from another module): `AX_LINK_BAD_OBJECT ... ELF relocation type 23: thread-local
   variables of C code are not supported yet`. The reader refuses what our own writer emits.
3. `no_mangle` (a `pub extern "C" fn` called from another module): `AX_TARGET_UNSUPPORTED_OP: x86_64-linux does not support
   foreign functions yet`. The interface of the other unit is taken for a foreign import.

The fixture of `tests/build/low_memory` uses no heap, and the compiler bundle did not meet the case, so every test was green.

Also in `d8bcd71f`:
- The comment at `LOW_MEM_UNIT_MAX_BYTES` says 2 MB and 1.3 MB; the constant is 3200000. Give the numbers of the shipped value.
- It carries code of T659b (`pipe_linux_soname_in_arena`, `dyn_soname`) and deletes the task file of T659b from the board without
  adding it to `doing/` or `done/`. Restore it: `git checkout 67a99c38 -- _workspaces/tasks/todo/T659b-*.md`, or commit it where it is.

## Acceptance
- [ ] `low_memory_matrix.py` has 0 wrong for `linux` (the `tls windows` lines belong to T659d), also with a compiler running on Linux.
- [ ] Its cases are tests in `tests/build/low_memory`, run on Linux by the Linux CI list; each fails with the code of `d8bcd71f`.
- [ ] Two modules that define the same strong `@no_mangle` symbol are still a duplicate-symbol error, not silently merged.
- [ ] The task file of T659b is on the board again.
- [ ] Self-build with `--low-memory` on Linux: fixed point, time and peak reported for the shipped unit size.
- [ ] Report `_workspaces/reports/T659c-report.md` with exact `## Files changed`.

## Out of scope
- Editing `docs/` or `bootstrap/axiom0/`. Falling back to the single-process path for heap programs: it defeats the mode.

## Log
- 2027-01-01 created by the review of Claude
- 2027-01-01 07:27:05 started (attempt 1) T659c-impl

- 2027-01-01 architect: paths extended per BLOCKED round 0.
- 2027-01-01 18:05:46 accepted by QA -> done
