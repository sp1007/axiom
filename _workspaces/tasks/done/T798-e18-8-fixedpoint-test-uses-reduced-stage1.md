---
id: T798
title: E18.8 — `fixedpoint.test` runs parity checks on the reduced stage-1 compiler and hits a stub
phase: P18-compiler-architecture-2-0
owner: axiom-qa
reviewer: axiom-architect
model: sonnet
gate_model: sonnet
depends: [T794]
priority: 11
status: done
attempts: 1
paths: [tests/selfhost/fixedpoint]
spec: [spec/decisions/ADR-0064-compiler-memory-budget-streaming-pipeline.md, spec/SPEC-20-selfhost.md]
covers: [REQ-OWNER-012]
timeout_min: 300
started: 2026-12-24 06:36:44
finished: 2026-12-24 10:58:42
---
# T798 — E18.8 — `fixedpoint.test` runs parity checks on the reduced stage-1 compiler and hits a stub

## Goal
`tests/selfhost/fixedpoint/fixedpoint.test` passes again. Since T794, `build_axiomc.py` without a flag builds a reduced `axiomc1` in which functions that a compiler build never
runs are stubs. The oracle then uses that `axiomc1` for its JSON and run parity checks.

## Scope
- Reproduce first: `axiomc1 check --json tests/ui/parse/bug_struct_no_name.ax` exits 97 with `stage-1 stub reached` (reported by T558b fix round 2, with the same result in three other snapshots).
- Pass `--full-stage1-bundle` in `ba_args` of `fixedpoint_oracle.py`, or, if the complete stage 1 needs too much memory for a normal test run, compare against a compiler that is complete
  without losing a check. State the measured peak memory in the report.
- Search `tests/` for other tests that run a reduced `axiomc1` on anything but a compiler build; fix those under `paths`, report the others with file and line.

## Acceptance
- [ ] `fixedpoint.test` passes with the same number of `json_checked` and `run_checked` programs as before T794, and none of its checks is removed.
- [ ] A wrong expectation still makes it fail (mutation).
- [ ] Task gate passes; report `_workspaces/reports/T798-report.md` with exact `## Files changed`.

## Out of scope
- The stub list (T796), the stub mechanism, `bootstrap/axiom0/`.

## Log
- 2026-12-23 created by orchestrator (finding of T558b fix round 2)
- 2026-12-24 06:36:44 started (attempt 1) T798-impl
- 2026-12-24 10:58:42 accepted by QA -> done
