---
id: T564y
title: CI fix — Windows bootstrap second error after T564z (fd0ab615)
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T564z]
priority: 0
status: done
attempts: 1
ci_fix: true
paths: [compiler, std]
started: 2026-12-31 23:28:29
finished: 2027-01-01 00:14:54
---

## Goal
CI muse still red fd0ab615, Windows bootstrap, fails later (~5min).
axiom0 check on bundle 0 errors; must run axiom0 build to see it.
Reproduce locally (axiom0 shim build on bundle), fix cause in
T558o/T564/T678/T599k diff, no weakening tests/CI.

## Acceptance
- Cause with evidence; minimal fix; axiom0 build passes locally.
- Targeted + smoke pass; state Windows leg still to prove.

## Log
- 2026-12-31 23:28:29 started (attempt 1) T564y-impl
- 2027-01-01 00:14:54 accepted by QA -> done
