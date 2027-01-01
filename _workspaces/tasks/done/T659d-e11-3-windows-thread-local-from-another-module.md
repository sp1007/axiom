---
id: T659d
title: E11.3 — On Windows a `@thread_local` static cannot be used from another module; `src/main.ax` from the project folder does not resolve
phase: P16-targets-platforms
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: []
priority: 1
status: done
attempts: 1
paths: [compiler/lir, compiler/target/x86_64, compiler/obj, compiler/driver, tests/run/concurrency/tls, tests/driver]
spec: [spec/SPEC-32-threads-sync.md]
covers: [REQ-OWNER-014]
started: 2027-01-01 07:27:07
finished: 2027-01-01 18:08:42
---
# T659d — E11.3 — Windows TLS across modules; relative source path

## Goal
Two obvious programs build.

## Context
Found in the review of T651q; both are older than it (the compiler of `main` at `67a99c38` has them).

1. Module `a`: `@thread_local pub static mut TL: i64 = 11` and `pub fn get() -> i64 { unsafe { TL } }`. Module `main`:
   `use a.TL`, `use a.get`, `fn main() -> i32 { unsafe { TL = TL + 1 }` newline `print_int(get()); 0 }`. Target `x86_64-windows`:
   `AX_LINK_UNDEFINED_SYMBOL: undefined symbol '.Lconst_27_TL' ... in function 'ax_main'`; it must print 12. `x86_64-linux` builds.
2. In the folder that holds `axiom.toml`, `axiomc build src/main.ax -o p.exe` reports `AX_NAME_UNRESOLVED_IMPORT` for every `use` of
   another module of the project. `./src/main.ax`, an absolute path, and `proj/src/main.ax` from the parent folder all work.

## Acceptance
- [ ] Point 1 runs on both targets at -O0 and -O1, and each thread sees its own copy when two modules write it.
- [ ] `python _workspaces/reports/T659c/low_memory_matrix.py <axiomc> <work dir> windows` has 0 wrong.
- [ ] Point 2 has a test for `src/main.ax` and for `main.ax` from inside `src`, on both hosts.
- [ ] Report `_workspaces/reports/T659d-report.md` with exact `## Files changed`.

## Out of scope
- Editing `docs/` or `bootstrap/axiom0/`.

## Log
- 2027-01-01 created by the review of Claude
- 2027-01-01 07:27:07 started (attempt 1) T659d-impl
- 2027-01-01 18:08:42 accepted by QA -> done
