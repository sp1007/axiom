---
id: T651w
title: E16.9 — Classify remaining Linux full-sweep ids (selfhost @link legs, windows std)
phase: P16-linux-host
owner: axiom-qa
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T651u]
priority: 5
status: done
attempts: 1
paths: [tests/windows-only.list, _workspaces/baseline-failures.txt]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md]
covers: [REQ-OWNER-015]
timeout_min: 300
started: 2026-12-29 07:50:37
finished: 2026-12-29 08:07:37
---
# T651w — Classify remaining Linux ids
Tier-2 sweep 2026-12-29 (T313): 10815 total, 100 FAIL, incl ~57 selfhost bundle native
legs `@link("kernel32")` and windows-named std tests, plus stale baseline
`perf/build_scaling/build_scaling_o1.test` now passing (remove line).
Classify mode-scoped windows-only with lifting task T659, interp legs keep running.
## Acceptance
- [x] Named ids exit 0 on Linux; simulated gate green; QA PASS.
- [x] No baseline additions without fix task; no cap weakening.
## Log
- 2026-12-29 created by architect from T313 round 1.
- 2026-12-29 07:50:37 started (attempt 1) T651w-impl
- 2026-12-29 08:07:37 accepted by QA -> done
