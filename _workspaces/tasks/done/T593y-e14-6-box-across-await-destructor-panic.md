---
id: T593y
title: E14.6 — box_across_await panics in destructor during unwinding
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T593z]
priority: 5
status: done
attempts: 1
paths: [compiler/mir, compiler/own, std, tests]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md]
covers: [REQ-OWNER-015]
timeout_min: 300
started: 2026-12-29 23:29:15
finished: 2026-12-29 23:54:55
---
# T593y — box_across_await destructor panic
Found by T593z QA: box_across_await compiles but panics "panic in a
destructor during unwinding", reproduced identically at HEAD with rc/once at
HEAD — pre-existing, previously masked. Root-cause and fix; drop exactly once.
## Acceptance
- [ ] box_across_await passes all legs; QA PASS; CI green.
## Log
- 2026-12-30 created by architect from T593z QA.
- 2026-12-29 23:29:15 started (attempt 1) T593y-impl
- 2026-12-29 23:54:55 accepted by QA -> done
