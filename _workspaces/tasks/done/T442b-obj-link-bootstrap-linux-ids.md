---
id: T442b
title: Bootstrap/obj-link Linux ids from Tier-2 sweep
phase: P13-freestanding
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T442a]
priority: 12
status: done
attempts: 1
paths: [tests/selfhost, tests/bootstrap, compiler/obj_link_driver, tests/windows-only.list]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md]
covers: [REQ-OWNER-015]
timeout_min: 300
started: 2026-12-29 09:20:35
finished: 2026-12-29 09:56:41
---
# T442b — Bootstrap/obj-link Linux ids
Tier-2 sweep 2026-12-29 (T313): reduced_compiler, fixedpoint, stage1_bootstrap,
obj_link_driver e2e/cli_edges/smoke fail on Linux. Diagnose each: real bug vs platform
classification with evidence.
## Acceptance
- [x] Named ids green or honestly classified; QA PASS.
## Log
- 2026-12-29 created by architect from T313 round 1.
- 2026-12-29 09:20:35 started (attempt 1) T442b-impl
- 2026-12-29 09:56:41 accepted by QA -> done
