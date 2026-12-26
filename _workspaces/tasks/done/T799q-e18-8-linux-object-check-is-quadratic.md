---
id: T799q
title: E18.8 — The check of the object for Linux walks all symbols and items for every reference
phase: P18-compiler-architecture-2-0
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T799p, T651g]
priority: 10
status: done
attempts: 1
paths: [compiler/driver/target_linux.ax, tests/perf/typeck_scaling]
spec: [spec/SPEC-76-performance-contract.md, spec/SPEC-80-linux-x86-64-elf-static.md]
covers: [REQ-OWNER-012, REQ-OWNER-015]
started: 2026-12-26 05:47:11
finished: 2026-12-26 07:31:37
---
# T799q — E18.8 — The check of the object for Linux walks all symbols and items for every reference

## Goal
A build for `--target x86_64-linux` is about as fast as one for Windows. T799p measured (2026-12-26) on `_workspaces/artifacts/T799l/static_mut_endless.ax` (4000 small functions): the stage `obj_final` takes 60 s for Linux and 0.04 s for Windows. The cross
build of the compiler still takes 406 s (Windows 110 to 180 s), and every self-build on Ubuntu has the same cost.

## Cause (read in the source by the orchestrator, not measured)
`linux_check_object` (`compiler/driver/target_linux.ax`) handles every relocation whose symbol has no section. For each it calls `lx_is_defined` twice (compares the name with every symbol) and `lx_item_of_symbol` (walks all items with their members, and
formats the name of every `static` into the arena on each walk). `linux_prepare_object` has the same kind of walk per undefined symbol.

## Scope
- Confirm the cause with a profile first (`--mem-stats` stage times, or a sampling debugger); a further cause in `compiler/link` or `compiler/elf` is a finding for the board.
- An index of the defined names, built once; each undefined symbol is judged once, not once per reference; the item is looked up only when a report needs it or through an index of names. The holder search may stay linear: it runs only for an error.
- Same images and same diagnostics as before, also the same first error when there are several.
- The frozen axiom0 compiles this file: annotate locals taken from a field that points to its own struct.

## Acceptance
- [ ] `obj_final` for Linux on the program above within twice the Windows time plus 1 s; a scaling test (1000 against 4000 functions, `--target x86_64-linux`) that fails on today's compiler.
- [ ] Byte-identical ELF images for all of `tests/smoke.list` and for the compiler itself, before and after; `tests/ui/linux_target` unchanged.
- [ ] Time of the Linux cross build before and after in the report.
- [ ] `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`, one build with `--force` and an empty `--cache-dir`; the task gate passes; report `_workspaces/reports/T799q-report.md` with exact `## Files changed`.

## Log
- 2026-12-26 created by the orchestrator (finding of T799p)
- 2026-12-26 05:47:11 started (attempt 1) T799q-impl
- 2026-12-26 07:31:37 accepted by QA -> done
