---
id: T796
title: E18.8 — Refresh the stage-1 stub list; `stage1_bootstrap` stops rebuilding a complete axiomc1
phase: P18-compiler-architecture-2-0
owner: axiom-qa
reviewer: axiom-architect
model: sonnet
gate_model: sonnet
depends: [T794, T558a, T558b]
priority: 62
status: todo
attempts: 0
paths: [tests/selfhost/stage1, tests/perf/memory, tools/bootstrap.py]
spec: [spec/decisions/ADR-0064-compiler-memory-budget-streaming-pipeline.md, spec/SPEC-20-selfhost.md]
covers: [REQ-OWNER-012]
timeout_min: 300
---
# T796 — E18.8 — Refresh the stage-1 stub list; `stage1_bootstrap` stops rebuilding a complete axiomc1

## Goal
T794 stubs functions of the stage-1 compiler that a compiler build never runs (`tests/perf/memory/stage1_stubs.txt`). T558a and T558b change which functions run and add new ones, so the list
must be recorded again. The test `stage1_bootstrap` needs stubbed functions and therefore builds its own complete axiomc1 (about 4.3 GB).

## Scope
- Run `python tools/bootstrap.py --record-stage1-stubs --seed <axiomc2.exe>` on a HEAD that contains T794, T558a and T558b. Commit the list and lower or confirm `b5_axiom0_stage1` in the baseline.
- `tests/selfhost/stage1`: run the `check --json` and test-slice steps on axiomc2. Keep one check that the stage-1 compiler, reduced, builds axiomc2.
- State in the report when the list must be recorded again (which signal of `memgate` or `build_axiomc.py` says so).

## Acceptance
- [ ] `build_axiomc.py --stage 3` with the reduced bundle: no fallback WARNING, stage-1 peak commit at most 3400 MB, `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`.
- [ ] `tests/selfhost/stage1` and `tests/build/stage1_bundle` pass; peak memory and time of `stage1_bootstrap.test` before and after are in the report.
- [ ] `memgate` PASS.
- [ ] Report `_workspaces/reports/T796-report.md` with exact `## Files changed`.

## Out of scope
- `bootstrap/axiom0/` (frozen). New stub mechanisms.

## Notes
- One heavy build at a time. If T588 to T591 are accepted before this task starts, record the list on the newer HEAD.

## Log
- 2026-12-22 created by architect (unblock-T558a, ADR-0067)
