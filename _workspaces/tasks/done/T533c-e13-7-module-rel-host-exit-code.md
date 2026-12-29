---
id: T533c
title: E13.7 — module_rel_dll host exits 13, expected 42 on Windows
phase: P13-freestanding
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T533b]
priority: 5
status: done
attempts: 1
paths: [compiler/link, tests/link/module_rel_dll]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md]
covers: [REQ-OWNER-005]
timeout_min: 300
started: 2026-12-29 14:45:05
finished: 2026-12-29 14:52:04
---
# T533c — module_rel host exit code
CI hosted 2026-12-29: 9330 total, 9325 pass, 1 fail. module_rel_dll host.exe exits 13
expected 42; stdout FN_RVA/STATE_RVA/PLUGIN_RET 84/GOLD 41/BAD_NULL all correct, and the
conformance leg passes. Crash fixed by T533b; remaining is exit-code path (main return
value clobbered/truncated by resolver wrapper or plugin call sequence).
## Acceptance
- [ ] module_rel_dll passes on Windows CI; local structural proof; QA PASS.
## Log
- 2026-12-29 created by architect from CI log.
- 2026-12-29 14:45:05 started (attempt 1) T533c-impl
- 2026-12-29 14:52:04 accepted by QA -> done
