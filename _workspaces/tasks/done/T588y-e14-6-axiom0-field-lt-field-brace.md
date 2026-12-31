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
status: done
attempts: 1
paths: [compiler/own/init.ax, tests/selfhost/axiom0_field_lt_check.py, tests/selfhost/axiom0_field_lt_check.test]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md]
covers: [REQ-OWNER-015]
timeout_min: 300
started: 2026-12-30 05:22:48
finished: 2026-12-30 05:25:08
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
- 2026-12-30 direct CI fix (not a QA verdict): line parenthesised, checker no longer lets a later `> (` hide a comparison.
  Real axiom0 `inspect --emit=ast` on the Windows bundle: old line AX_PARSE_EXPECTED_TOKEN, fixed bundle rc=0.
  Close this task when the Windows CI bootstrap is green.
- 2026-12-30 CI GREEN for 05b0bcf2 (Windows, Linux, equal Linux hash). Left for this task: the QA verdict only.
- 2026-12-30 05:22:48 started (attempt 1) T588y-impl
- 2026-12-30 05:25:08 accepted by QA -> done
