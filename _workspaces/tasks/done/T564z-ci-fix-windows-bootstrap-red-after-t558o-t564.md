---
id: T564z
title: CI fix — Windows bootstrap red after T558o/T564 (bca1b186)
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T564]
priority: 0
status: done
attempts: 1
ci_fix: true
paths: [compiler, std, tests/run/closure_refill, tests/run/iter_gen, tests/windows-only.list]
started: 2026-12-31 22:08:08
finished: 2026-12-31 23:01:13
---

## Goal
CI on muse red at bca1b186, Windows bootstrap step; last green 7919666c.
Reproduce locally (axiom0 parse + stage build as far as Linux allows),
find cause in T558o/T564 diff, fix without weakening tests/CI.

## Acceptance
- Cause identified with evidence; fix minimal.
- axiom0_parse_check OK; targeted tests pass; smoke pass.
- State what Windows leg still must prove.

## Log
- 2026-12-31 22:08:08 started (attempt 1) T564z-impl
- 2026-12-31 23:01:13 accepted by QA -> done
