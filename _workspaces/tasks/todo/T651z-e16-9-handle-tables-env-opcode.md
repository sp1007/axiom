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
status: todo
attempts: 0
paths: [compiler, std, tests]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md]
covers: [REQ-OWNER-015]
timeout_min: 300
---
# T651z — Diagnose last real Linux fails
Tier-2 round 2 (T313): 11 FAIL left, 6 ids need real diagnosis: handle_tables x4
(incl native segfault), env_name diff 3 legs, opcode_semantics build fail.
Fix root causes; classify only with platform proof. No weakening.
## Acceptance
- [ ] Named ids green on Linux or honestly classified; QA PASS.
## Log
- 2026-12-29 created by architect from T313 round 2.
