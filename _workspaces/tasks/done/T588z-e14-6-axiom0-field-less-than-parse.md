---
id: T588z
title: E14.6 — axiom0 cannot parse field access before `<` in own/init.ax
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T588b]
priority: 0
status: done
attempts: 1
paths: [compiler/own/init.ax, tests]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md]
covers: [REQ-OWNER-015]
timeout_min: 300
started: 2026-12-29 20:46:37
finished: 2026-12-29 20:55:28
---
# T588z — axiom0 field `<` parse
CI #348 Windows bootstrap red: frozen axiom0 parses `place.proj_count < 2`
(compiler/own/init.ax, from T588b) as generic arguments, AX_PARSE_EXPECTED_TYPE.
Reproduced locally with axiom0 C build; `(place.proj_count) < 2` builds Stage-1 clean.
Fix the line, pin the pattern (archcheck or agree test), never edit frozen axiom0.
Lesson for impl briefs: no `field < expr` in compiler/std; use `<=` or parentheses.
## Acceptance
- [ ] axiom0 builds reduced Windows bundle rc=0; pattern pinned; QA PASS; CI green.
## Log
- 2026-12-30 created by architect from local triage.
- 2026-12-29 20:46:37 started (attempt 1) T588z-impl
- 2026-12-29 20:55:28 accepted by QA -> done
