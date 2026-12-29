---
id: T558v
title: E14.2 — closure_in_default_err diagnostic missing on CI
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T558j]
priority: 5
status: done
attempts: 1
paths: [compiler/own, compiler/mir, tests/ui/trait_default_own]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md]
covers: [REQ-OWNER-015]
timeout_min: 300
started: 2026-12-29 16:20:48
finished: 2026-12-29 16:54:04
---
# T558v — closure_in_default_err on CI
CI hosted 2026-12-29: 9357 total, 9352 pass, 1 fail:
`ui/trait_default_own/closure_in_default_err.ax: missing diagnostics: ERROR
AX_MOVE_USE_AFTER_MOVE at line 16`. Test added by T558j; passes on Linux, diagnostic
absent on CI target — own-check path differs by target or fixture is host-sensitive.
Diagnose and fix root cause; do not weaken the diagnostic.
## Acceptance
- [ ] Test passes on CI CI and Linux; QA PASS.
## Log
- 2026-12-29 created by architect from CI log.
- Linux CI hosted subset fails identically (9357 total, same single fail), so it is not
  Windows-specific; local taskgate passed, investigate compiler/seed difference.
- 2026-12-29 16:20:48 started (attempt 1) T558v-impl
- 2026-12-29 16:54:04 accepted by QA -> done
