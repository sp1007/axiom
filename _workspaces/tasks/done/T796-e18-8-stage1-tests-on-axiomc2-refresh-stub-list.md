---
id: T796
title: E18.8 — Record the stage-1 stub list again after the P14/P13 compiler changes
phase: P18-compiler-architecture-2-0
owner: axiom-qa
reviewer: axiom-architect
model: sonnet
gate_model: sonnet
depends: [T794, T528a, T558a, T558b]
priority: 11
status: done
attempts: 1
paths: [tests/perf/memory, tools/build_axiomc.py, tools/bootstrap.py]
spec: [spec/decisions/ADR-0064-compiler-memory-budget-streaming-pipeline.md, spec/SPEC-20-selfhost.md]
covers: [REQ-OWNER-012]
timeout_min: 300
started: 2026-12-26 10:50:04
finished: 2026-12-26 14:05:46
---
# T796 — E18.8 — Record the stage-1 stub list again after the P14/P13 compiler changes

## Goal
T794 stubs functions of the stage-1 compiler that a compiler build never runs (`tests/perf/memory/stage1_stubs.txt`). T528a, T558a and T558b change which functions run and add new
ones, so the list must be recorded again. `stage1_bootstrap` itself (no complete axiomc1 in normal test runs) is fixed by T794 round 1 (T794-qa F2) and is not part of this task.

## Scope
- Run `python tools/bootstrap.py --record-stage1-stubs --seed <axiomc2.exe>` on a HEAD that contains T794, T528a, T558a and T558b. Commit the list, and lower or confirm `b5_axiom0_stage1` in the baseline.
- T794-qa N2: the free-memory check before a complete stage 1 uses the recorded peak of a complete stage 1, not the lower one of a reduced build. If T794 already does this, say so in the report.

## Acceptance
- [ ] `build_axiomc.py --stage 3` with the reduced bundle: no fallback WARNING, stage-1 peak commit at most 3400 MB, `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`.
- [ ] `tests/selfhost/stage1` and `tests/build/stage1_bundle` pass with the new list, the sweep-only tests (`reduced_compiler`, `full_stage1_parity`) included.
- [ ] A forced fallback (one live function in the list) reports the peak estimate of the complete bundle in its memory check.
- [ ] `memgate` PASS.
- [ ] Report `_workspaces/reports/T796-report.md` with exact `## Files changed`.

## Out of scope
- `bootstrap/axiom0/` (frozen). New stub mechanisms. Changes of `tests/selfhost/stage1`.

## Notes
- One heavy build at a time. If T588 to T591 are accepted before this task starts, record the list on the newer HEAD.

## Log
- 2026-12-22 created by architect (unblock-T558a, ADR-0067)
- 2026-12-23 architect (arch-followups-1223): narrowed; `stage1_bootstrap` moved to T794 round 1 (`tests/selfhost/stage1/stage1_oracle.py` is in its paths); depends += T528a
- 2026-12-23 orchestrator: priority 11. The list is stale on HEAD: `reduced_compiler.test` stops at `mb_emit_storage_dead` (rc 97), and a full chain falls back to the complete bundle (about 4.3 GB). Remove the baseline line of that test.
- 2026-12-24 architect (unblock-T558a cycle 2): depends unchanged; run it after T558a, on the HEAD of that moment. T558k and T558a both change which functions run. T558i, T599 and T588-T591 follow later; do not wait for them
- 2026-12-26 10:50:04 started (attempt 1) T796-impl
- 2026-12-26 14:05:46 accepted by QA -> done
