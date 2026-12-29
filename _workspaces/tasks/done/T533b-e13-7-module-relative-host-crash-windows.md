---
id: T533b
title: E13.7 — Module-relative host EXE crashes on Windows (LoadLibrary leg)
phase: P13-freestanding
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T533]
priority: 5
status: done
attempts: 1
paths: [compiler/link, compiler/lir, tests/link/module_rel_dll, tests/conformance/p13/e13_7_module_relative]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md]
covers: [REQ-OWNER-005]
timeout_min: 300
started: 2026-12-29 08:57:08
finished: 2026-12-29 09:20:29
---
# T533b — Module-relative host crash on Windows

## Evidence (CI #329 hosted subset, owner-pasted 2026-12-29)
9330 total, 9324 pass, 2 fail — both module-relative native legs:
- `conformance/p13/e13_7_module_relative/module_relative_conformance.test`: game_host.exe
  exited 3221225477 (0xC0000005), expected 42; stdout `FN_RVA 8688 / STATE_RVA 16384`.
- `link/module_rel_dll/module_rel_dll.test`: host.exe same crash and stdout.
low_memory now passes (T651v proven on Windows). Crash is after printing RVAs, i.e. in
LoadLibraryW/plugin call or descriptor resolution at runtime.

## Scope
- Diagnose resolver stub/descriptor/reloc runtime path; structural PE checks locally,
  fix codegen/linker. No test weakening.

## Acceptance
- [ ] Both tests pass on Windows CI; local structural proof; QA PASS.

## Log
- 2026-12-29 created by architect from CI #329 log.
- 2026-12-29 08:57:08 started (attempt 1) T533b-impl
- 2026-12-29 09:20:29 accepted by QA -> done
