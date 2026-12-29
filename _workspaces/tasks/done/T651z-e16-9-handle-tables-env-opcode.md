---
id: T651z
title: E16.9 — Diagnose handle_tables segfault, env_name diff, opcode_semantics on Linux
phase: P16-linux-host
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T651x]
priority: 5
status: done
attempts: 1
paths: [compiler, std, tests]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md]
covers: [REQ-OWNER-015]
timeout_min: 300
started: 2026-12-29 10:53:06
finished: 2026-12-29 11:06:09
---
# T651z — Diagnose last real Linux fails
Tier-2 round 2 (T313): 11 FAIL left, 6 ids need real diagnosis: handle_tables x4
(incl native segfault), env_name diff 3 legs, opcode_semantics build fail.
Fix root causes; classify only with platform proof. No weakening.
## Acceptance
- [ ] Named ids green on Linux or honestly classified; QA PASS.
## Log
- 2026-12-29 created by architect from T313 round 2.
- 2026-12-29 10:53:06 started (attempt 1) T651z-impl
- 2026-12-29 11:06:09 accepted by QA -> done
