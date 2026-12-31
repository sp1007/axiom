---
id: T799z
title: E18.8 — Stage 1 (axiom0) needs 3.9 GB, over the memory limit
phase: P18-compiler-architecture-2-0
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T796]
priority: 14
status: done
attempts: 1
paths: [tools/bootstrap.py, tools/build_axiomc.py, tests/perf/memory, tests/build/stage1_bundle]
spec: [spec/SPEC-76-performance-contract.md]
covers: []
started: 2026-12-31 10:46:48
finished: 2026-12-31 11:31:00
---
# T799z — E18.8 — Stage 1 (axiom0) needs 3.9 GB, over the memory limit

## Goal
The memory gate of sweep 19 (17024594) fails in one workload: `b5_axiom0_stage1: rss_mb 3931.3 > baseline 3160.0 x 1.15 (+24.4 %)`.
No single commit did it: 3590 MB at T588, about 3700 MB in a later build, 3931 MB now, with the stub list recorded again. The memory follows the size of the reduced bundle, 9.33 MB of 12.45 MB.
axiom0 is frozen, so the way out is a smaller stage-1 bundle.

## Scope
- Stage 1 only has to compile the compiler at one optimization level. Find the modules that still go in complete and are not used for that (language server, formatter, documentation, back ends other than the host, optimizer passes that are off) and stub them.
- Do not raise the baseline. If 3634 MB cannot be reached, the report gives the measured split by module and the architect decides.

## Acceptance
- [ ] `memgate` passes `b5_axiom0_stage1` with the baseline as it is.
- [ ] Full chain from axiom0: FIXED-POINT OK and STAGE0-GUARD OK, no retry with the complete bundle.
- [ ] Report `_workspaces/reports/T799z-report.md` with memory and time before and after, and exact `## Files changed`.

## Out of scope
- `docs/`, `bootstrap/axiom0/`.

## Log
- 2026-12-31 created by full run 19
- 2026-12-31 10:46:48 started (attempt 1) T799z-impl
- 2026-12-31 11:31:00 accepted by QA -> done
