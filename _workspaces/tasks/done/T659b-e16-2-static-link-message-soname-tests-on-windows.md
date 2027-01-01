---
id: T659b
title: E16.2 — Readable error for `@link` in a static link, DT_SONAME, suites that run on every host
phase: P16-targets-platforms
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T659a]
priority: 1
status: done
attempts: 1
paths: [compiler/driver/target_linux.ax, compiler/link/elf_dyn, tests/conformance/p16, tests/run/linux_dyn, tests/ui/linux_target, compiler/driver/stages/build.ax, tests/ci-hosted-linux.list, tools/ci_hosted.py, tools/tests/test_ci_hosted.py]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md, spec/SPEC-82-linux-elf-dynamic.md]
covers: []
started: 2027-01-01 05:24:16
finished: 2027-01-01 18:07:17
---
# T659b — E16.2 — Readable error for `@link` in a static link, DT_SONAME, suites that run on every host

## Goal
An error says what to write instead, and the tests of T659/T660 run wherever the runner runs them.

## Context
Found in the review of T659a (`677cf9dc`) with the broad test pass on Windows.

1. `@link("m") extern "C" { fn sqrt(x: f64) -> f64; }` without `--pie` reports `AX_LINK_UNDEFINED_SYMBOL: m$sqrt`. Before T659 the
   error named `@link`. `m$sqrt` is an internal name; say `sqrt` from library `m`, and that `--pie -lm` links it (REQ-OWNER-014).
2. A cross build from Windows with `-lc` needs a `libc.so` in a `-L` folder. The message should say so for the system libraries.
3. `DT_SONAME` is absent in an Axiom `.so` (AXS-ELFD-004); the suite prints it as FINDING.
4. Seven tests failed on Windows and no CI list names them, so nobody saw it: `encode/aarch64/a64_as_diff` and `run/linux_dyn`
   (newline), the four of `e16_2_linux_elf_dyn` (MinGW `gcc`/`readelf`), and `e16_9_linux_x64_static/rejections` still demanded
   the refusal of `--kind dll`. Repaired in the import. A task that lifts a refusal searches `tests/` for its error code.

## Acceptance
- [ ] Points 1 and 2 have a UI test with the exact text; point 3 is a check, not a FINDING.
- [ ] `e16_2_linux_elf_dyn`, `e16_3_aarch64_linux`, `run/linux_dyn` and `a64_as_diff` run in the Linux CI list, within its time bound.
- [ ] Report `_workspaces/reports/T659b-report.md` with exact `## Files changed`.

## Out of scope
- Editing `docs/` or `bootstrap/axiom0/`.

## Log
- 2027-01-01 created by the review of Claude
- 2027-01-01 05:24:16 started (attempt 1) T659b-impl

- 2027-01-01 architect: paths extended per BLOCKED round 0.

- 2027-01-01 architect: paths extended per BLOCKED round 1.
- 2027-01-01 18:07:17 accepted by QA -> done
