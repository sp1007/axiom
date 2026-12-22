---
id: T795
title: E18.8 — Re-measure the B6 wall-time ratio on an idle machine before v1.0
phase: P18-compiler-architecture-2-0
owner: axiom-qa
reviewer: axiom-architect
model: sonnet
gate_model: sonnet
depends: [T793, T794, T322, T796]
priority: 5
status: todo
attempts: 0
paths: [tests/perf/memory, _workspaces/reports/T795-memory-remeasure.md]
spec: [spec/SPEC-76-performance-contract.md, spec/decisions/ADR-0064-compiler-memory-budget-streaming-pipeline.md]
covers: [REQ-OWNER-012]
---
# T795 — E18.8 — Re-measure the B6 wall-time ratio on an idle machine before v1.0

## Goal
SPEC-76 AXS-MEM-007 (`--low-memory` wall time at most 2x the default) was accepted in T790 from runs on a busy machine, where
single pairs gave ratios from 1.04 to 2.11. Confirm it with clean numbers on the compiler that v1.0 ships.

## Scope
- `python tests/perf/memory/certify.py --groups self --runs 3` on an idle machine. Priority 5 makes the scheduler run this task
  alone; also check before each run that `other_heavy` is empty and that CPU load without the build is below 10 %, and discard
  and repeat a run that fails the check.
- Alternate default and low-memory runs. Report the median ratio and the ratio of the fastest runs.

## Acceptance
- [ ] Three clean pairs in a committed CSV; median ratio at most 2.0; B5 at most 1024 MB and B6 at most 512 MB in every run.
- [ ] Spread of each mode at most 10 % (otherwise the machine was not idle: repeat).
- [ ] Ratio above 2.0: `STATUS: BLOCKED` with the numbers; the limit is not relaxed.
- [ ] `_workspaces/reports/T795-memory-remeasure.md` with a Vietnamese `## Tóm tắt`; report `_workspaces/reports/T795-report.md`.

## Out of scope
- Compiler changes; editing `docs/`.

## Log
- 2026-12-22 created by architect (unblock-T558 cycle 2)
- 2026-12-22 architect (unblock-T558a, ADR-0067): depends += T796 (measure with the refreshed stub list)
