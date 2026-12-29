---
id: T651v
title: E16.9 — --low-memory per-module build resolves std imports (CI hosted subset)
phase: P16-linux-host
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T651u]
priority: 5
status: done
attempts: 1
paths: [compiler/driver, tests/build/low_memory]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md]
covers: [REQ-OWNER-015]
timeout_min: 300
started: 2026-12-29 06:21:53
finished: 2026-12-29 06:42:07
---
# T651v — E16.9 — --low-memory std resolution

## Evidence (CI Windows hosted subset, 2026-12-29, owner-pasted log)
`build/low_memory/low_memory_per_module.test` FAIL: `-O0 --low-memory build #1 failed (1):
error[AX_NAME_UNRESOLVED_IMPORT]: use path does not name an existing item or module
--> src/fmt.ax:3:5 use std.io.println`. One of 5 hosted-subset failures (9326 total).

## Scope
- Reproduce locally if possible (cross-target or Linux low-memory build), find why per-module
  low-memory mode loses std root/module resolution, fix in driver.
- Pin with the existing test; no weakening.

## Acceptance
- [ ] low_memory_per_module passes; targeted+smoke+archcheck clean; QA PASS.
- [ ] Windows CI hosted subset no longer lists this id (final proof after push).

## Log
- 2026-12-29 created by architect from CI hosted log.
- 2026-12-29 06:21:53 started (attempt 1) T651v-impl
- 2026-12-29 06:42:07 accepted by QA -> done
