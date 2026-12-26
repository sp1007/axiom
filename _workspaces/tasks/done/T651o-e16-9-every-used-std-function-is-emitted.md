---
id: T651o
title: E16.9 — Every function a program uses is emitted: std calls in any module, functions in tables, generic instances in libraries
phase: P16-targets-platforms
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T651f]
priority: 14
status: done
attempts: 1
paths: [compiler/driver/pipeline.ax, compiler/backend/session.ax, compiler/link, tests/build/std_reach]
spec: [spec/SPEC-26-windows-artifact-kinds.md, spec/SPEC-27-separate-compilation-linker-v2.md]
covers: [REQ-OWNER-014]
started: 2026-12-26 18:17:28
finished: 2026-12-26 19:55:57
---
# T651o — E16.9 — Every function a program uses is emitted: std calls in any module, functions in tables, generic instances in libraries

## Goal
Correct programs that pass `check` and run in the interpreter do not link. Reproduced on Windows, 2026-12-25:

| Program | `build` |
|---|---|
| two modules; only `src/z.ax` (after `main.ax`) calls `std.io.println` or `std.path.is_separator` | `AX_LINK_UNDEFINED_SYMBOL`; with `--low-memory` it works; named `b.ax` it works too |
| `let t = [is_separator; 2]` | `AX_LINK_UNDEFINED_SYMBOL` (all targets) |
| `static T: [2]fn(u8) -> bool = [is_separator, is_separator];` | `AX_LINK_UNDEFINED_SYMBOL` (all targets) |
| two modules, each with a private `fn h<T>(x: T)`, one returns `T`, the other `i32` | `AX_LINK_ABI_MISMATCH` for `b.h`; with equal signatures and different bodies the result is right |
| `--kind lib` of a module that uses a generic function of std (T558a-qa, T558k-qa; not repeated here) | the instance is undefined; the linker takes it for a DLL import, and the program does not start |

## Cause (read in the source)
`pipe_mark_body_std_refs` (`compiler/driver/pipeline.ax`) marks the used std functions by looking at a list of rvalue kinds: `USE`, `CAST`, `UNARY_OP`, `BINARY_OP`, `AGGREGATE`. `REPEAT` and `OVERFLOWS_BINARY_OP` and the vector kinds are missing; initialisers of statics are
not visited at all. The walk covers `bodies_buf[0..fn_count]`; why the module after the first is not in it is to be found.

## Scope
- One walk that visits every operand of a body (a shared visitor over all rvalue, statement and terminator kinds, so that a new kind cannot be forgotten: an unknown kind is an internal error), over all bodies of all modules, and over the initialisers of statics,
  constants and vtables. Default build, `--low-memory`, object cache and incremental path use the same one.
- The generic instance of a private function carries the module in every table that the linker compares, not only in the symbol.
- `--kind lib` and `--kind obj` contain the generic instances they use. An undefined Axiom symbol is an error at link time, never an assumed DLL import.

## Acceptance
- [ ] `tests/build/std_reach`: each row as a program (stdout and exit code), in both build modes, module names before and after `main`; functions in `[f; n]`, array literals, struct fields, `static`, `const`, enum payloads, passed as arguments, returned.
- [ ] The same programs with `--target x86_64-linux` in WSL; the `--kind lib` row linked into a program that runs.
- [ ] No image grows without a reason: size of the smoke programs before and after in the report.
- [ ] `FIXED-POINT (O1) OK`; the task gate passes; report `_workspaces/reports/T651o-report.md` with exact `## Files changed`.

## Out of scope
- `docs/`, `bootstrap/axiom0/`.

## Notes
- Programs: `_workspaces/parked/arch-findings-1225/fntable.ax`, `fntable2.ax`; the others are three-line packages.
- Priority: loud errors with a way around, hence after the Linux tasks (REQ-OWNER-015). If T651g to T651i meet the first row, run it at once.

## Log
- 2026-12-25 created by architect (arch-findings-1225; found by T651b, its check, and the check of T651f)
- 2026-12-26 18:17:28 started (attempt 1) T651o-impl
- 2026-12-26 19:55:57 accepted by QA -> done
