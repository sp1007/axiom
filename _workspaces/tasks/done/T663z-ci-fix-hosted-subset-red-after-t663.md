---
id: T663z
title: CI fix — hosted subset red after T663 (122a3f22)
phase: P16-targets-platforms
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T663]
priority: 0
status: done
attempts: 1
ci_fix: true
paths: [compiler, std, tests]
started: 2027-01-01 01:35:48
finished: 2027-01-01 02:02:40
---

## Goal
CI muse red at 122a3f22, Windows hosted subset step; green e78ee75d.
Find failing hosted tests (annotations via ci_status / local hosted
subset run), fix cause, no weakening tests/CI.

## Acceptance
- Cause with evidence; minimal fix; hosted subset passes locally.
- State Windows leg still to prove.

## Log
- 2027-01-01 01:35:48 started (attempt 1) T663z-impl
- 2027-01-01 02:02:40 accepted by QA -> done
