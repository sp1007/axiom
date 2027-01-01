---
id: T651q
title: E16.9 — `--low-memory` compiles the compiler in usable time, with the same program behaviour
phase: P16-targets-platforms
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T651g, T799f, T799p]
priority: 14
status: done
attempts: 1
paths: [compiler/driver/pipeline.ax, compiler/driver/opts.ax, tests/driver/low_memory, compiler/driver/stages/build.ax, compiler/driver/target_linux.ax, compiler/elf/image.ax, spec/SPEC-76-performance-contract.md, tests/build/low_memory, tests/run/low_memory, tests/perf/memory/b6_gate]
spec: [spec/SPEC-76-performance-contract.md, spec/decisions/ADR-0068-linux-host-first.md]
covers: [REQ-OWNER-012]
timeout_min: 300
started: 2027-01-01 03:39:30
finished: 2027-01-01 07:01:05
---
# T651q — E16.9 — `--low-memory` compiles the compiler in usable time, with the same program behaviour

## Goal
A self-build with `--low-memory` takes 80 minutes to 3 hours per stage (122 units, 40 to 90 s each). T651g (2026-12-26) found the cause: every unit runs the whole front end over the 10 MB bundle again and lexes it 3 to 4 times. Split off from T651g:
the change belongs to the design of this mode, not to the Linux host.

## Scope
- Find the design: one front end and many back ends, or units that read interfaces instead of the whole source. Decide with measurements of time and peak memory; the mode exists for machines with little memory, so its peak must stay clearly below
  the default build's.
- T799f removes the repeated lookups first (`pipe_check_spawn_send`, about 22 % of a unit); start from its result.
- Is the image of this mode meant to equal the default image? It links objects per unit, so probably not. Decide and write it into SPEC-76.

## Acceptance
- [ ] seed -> axiomc1 -> axiomc2 -> axiomc3 with `--low-memory` is a fixed point on Windows and in WSL. The reduced stage 1 survives this path (it stopped at the stub `compiler.link.linker.pe_write_buf_to_path_bytes`).
- [ ] The compiler built this way and the default one write byte-identical output for at least 30 programs of `tests/smoke.list`.
- [ ] Time per stage at most 3 times the default build; peak memory of both in the report.
- [ ] Task gate passes; memgate PASS; report `_workspaces/reports/T651q-report.md` with exact `## Files changed`.

## Log
- 2026-12-26 created by orchestrator, split off from T651g (measurements in T651f-report.md and T651g-report.md)
- 2027-01-01 03:39:30 started (attempt 1) T651q-impl

- 2027-01-01 architect: paths extended per BLOCKED round 0.
- 2027-01-01 architect path-unblock: impl round 0 BLOCKED (fix outside paths, measured Linux --low-memory peak 981 MB > default 867 MB, Windows-target 4.4x > 3x bar); paths extended with build.ax, target_linux.ax, elf/image.ax, SPEC-76, tests/build+run/low_memory per report. Bar unchanged.
- 2027-01-01 07:01:05 accepted by QA -> done
