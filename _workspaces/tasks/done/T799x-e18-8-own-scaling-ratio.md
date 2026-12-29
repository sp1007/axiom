---
id: T799x
title: E18.8 — own_scaling ratio ~10x vs limit 8.00 on Linux
phase: P18-performance
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T799i]
priority: 12
status: done
attempts: 1
paths: [compiler/own, compiler/mir/drop.ax, tests/perf/own_scaling]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md]
covers: [REQ-OWNER-012]
timeout_min: 300
started: 2026-12-29 06:05:36
finished: 2026-12-29 06:21:46
---
# T799x — E18.8 — own_scaling ratio

## Goal
`perf/own_scaling/own_scaling.test` fails consistently on Linux: own 200->800 ratio
~10.0-10.55 vs limit 8.00, also at -j1 (T799u QA, 2026-12-29). Not load noise. It blocks
the T313 full-suite line.

## Scope
- Diagnose whether the superlinear term is real (algorithmic) or a Linux measurement
  artifact; fix the algorithm or, only with proof, recalibrate the fixture. Never raise
  the limit to go green (REQ-OWNER-012).

## Acceptance
- [ ] own_scaling passes on Linux with margin, or root cause proven and fixture fixed.
- [ ] Byte-identical output, fixed-point, report STATUS COMPLETE, QA PASS.

## Log
- 2026-12-29 created by architect from T799u QA + T313 BLOCKED.
- 2026-12-29 06:05:36 started (attempt 1) T799x-impl
- 2026-12-29 06:21:46 accepted by QA -> done
