---
id: T588y
title: E14.6 — axiom0 cannot parse `a.field < b.field {` in own/init.ax
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T588z]
priority: 0
status: todo
attempts: 0
paths: [compiler/own/init.ax, tests/selfhost]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md]
covers: [REQ-OWNER-015]
timeout_min: 300
---
# T588y — axiom0 field < field {
CI Windows bootstrap 2026-12-30: AX_PARSE_EXPECTED_TOKEN at
`let n = if a.proj_count < b.proj_count { ... }` compiler/own/init.ax:3699,
both bundles. T588z checker missed this shape. Parenthesize, strengthen
checker to catch it, never edit frozen axiom0.
## Acceptance
- [ ] Checker catches original line; fixed line passes; QA PASS; CI bootstrap green.
## Log
- 2026-12-30 created by architect from CI log.
