---
id: T651y
title: E16.9 — Classify last Linux sweep ids + harness task headings
phase: P16-linux-host
owner: axiom-qa
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T651w]
priority: 5
status: done
attempts: 1
paths: [tests/windows-only.list, _workspaces/tasks/done/T442b-obj-link-bootstrap-linux-ids.md, _workspaces/tasks/done/T651w-e16-9-classify-remaining-linux-ids.md, _workspaces/tasks/done/T651x-e16-9-std-num-io-write-failed.md]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md]
covers: [REQ-OWNER-015]
timeout_min: 300
started: 2026-12-29 10:48:45
finished: 2026-12-29 10:52:59
---
# T651y — Classify last ids + harness
Tier-2 round 2 (T313): std_reach, panic_hook_slot x2 are @link/DLL platform ids missed
by earlier classification; harness_check flags 3 done task files missing ## Acceptance.
Classify with evidence + lifting task; add headings. No baseline, no weakening.
## Acceptance
- [ ] Named ids exit 0 on Linux; harness_check clean; QA PASS.
## Log
- 2026-12-29 created by architect from T313 round 2.
- 2026-12-29 10:48:45 started (attempt 1) T651y-impl
- 2026-12-29 10:52:59 accepted by QA -> done
