---
id: T593z
title: E14.6 — OnceCell take moves element out of [1]T, blocked by T593 check
phase: P14-comptime-2-0-reflection-genera
owner: axiom-stdlib
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T593]
priority: 5
status: done
attempts: 1
paths: [std/sync, tests]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md]
covers: [REQ-OWNER-015]
timeout_min: 300
started: 2026-12-29 22:58:11
finished: 2026-12-29 23:28:58
---
# T593z — OnceCell take
QA T599c found pre-existing at HEAD: modules/std_on_demand fails
AX_MOVE_OUT_OF_PLACE at std/sync/once.ax:313 `Option.Some(tmp[0])` moving T
out of [1]T (T593 element-move check). Also 4 ui/copy_generic/qa_item_* fails
from same check. Fix std body properly (unsafe read / restructure), fix or
classify qa_item tests, no check weakening.
## Acceptance
- [ ] std_on_demand and qa_item tests pass; QA PASS; CI green.
## Log
- 2026-12-30 created by architect from T599c QA.
- 2026-12-29 22:58:11 started (attempt 1) T593z-impl
- 2026-12-29 23:28:58 accepted by QA -> done
