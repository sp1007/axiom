---
id: T589z
title: E14.6 — assignment through mut_view slice wrongly rejected as move out of view
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T589]
priority: 5
status: done
attempts: 1
paths: [compiler/own, tests/run/parity/mir_builder]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md]
covers: [REQ-OWNER-015]
timeout_min: 300
started: 2026-12-29 22:28:06
finished: 2026-12-29 22:35:41
---
# T589z — assign through mut_view slice
CI hosted 2026-12-30: 9402 total, 9389 pass, 9 fail. Bootstrap passed.
`elem_store_through_view_drop.ax:23 v[i] = make_s(...)` and
`qa_mir_builder_edges.ax:81 mv[base_i+1] = Track{...}` rejected
AX_MOVE_OUT_OF_PLACE cannot move out of a view — assignment target through
mut_view is a write, not a move-out. Fix root cause, keep move-out check.
(qa_ok_generic_fn in same log already fixed by T590.)
## Acceptance
- [ ] Both tests pass all legs; move-out-of-view still blocked; QA PASS; CI green.
## Log
- 2026-12-30 created by architect from CI log.
- 2026-12-29 22:28:06 started (attempt 1) T589z-impl
- 2026-12-29 22:35:41 accepted by QA -> done
