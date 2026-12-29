---
id: T651x
title: E16.9 — std/num AX_IO_WRITE_FAILED on Linux (21 tests)
phase: P16-linux-host
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T651v]
priority: 5
status: done
attempts: 1
paths: [compiler/driver, std/num, tests/std/num]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md]
covers: [REQ-OWNER-015]
timeout_min: 300
started: 2026-12-29 08:07:42
finished: 2026-12-29 08:20:59
---
# T651x — std/num IO write failed
Tier-2 sweep 2026-12-29 (T313): 21 std/num tests fail AX_IO_WRITE_FAILED on Linux.
Diagnose real cause (compiler/driver/fixture), fix, no weakening.
## Acceptance
- [x] std/num suite green on Linux; QA PASS.
## Log
- 2026-12-29 created by architect from T313 round 1.
- 2026-12-29 08:07:42 started (attempt 1) T651x-impl
- 2026-12-29 08:20:59 accepted by QA -> done
