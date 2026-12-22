---
id: T793
title: E18.8 — Automatic B6 gate: `--low-memory` self-build peak in full runs and phase gates
phase: P18-compiler-architecture-2-0
owner: axiom-qa
reviewer: axiom-architect
model: sonnet
gate_model: sonnet
depends: [T790]
priority: 60
status: done
attempts: 1
paths: [tools/memgate.py, tests/perf/memory, .claude/skills/axiom-tasks/scripts/fullrun.py, .claude/skills/axiom-tasks/scripts/selftest.py]
spec: [spec/SPEC-76-performance-contract.md, spec/decisions/ADR-0064-compiler-memory-budget-streaming-pipeline.md]
covers: [REQ-OWNER-012]
started: 2026-12-22 09:15:18
finished: 2026-12-22 10:39:15
---
# T793 — E18.8 — Automatic B6 gate: `--low-memory` self-build peak in full runs and phase gates

## Goal
REQ-OWNER-012 asks for budgets that are checked automatically. B6 (axiomc self-build with `--low-memory`, 512 MB) is measured
only by the manual `certify.py`. Make it part of the regression gate (SPEC-76 AXS-MEM-003).

## Scope
- `memgate --corpus full` gets a workload `b6_selfbuild_low_memory`: cap 512 MB under M2, ratchet against `baseline.json`, measured
  by compiling the axiomc bundle with `--low-memory` (reuse the code of `certify.py`), or read from a build log if one has it.
- `fullrun.py` runs it in both tiers and in phase gates, next to B5; the sweep is not `--clean` without it.
- The ratio of its wall time to the default build is printed as information only, never a verdict (loaded machine; T795).
- B5 early warning: print a WARN line above 970 MB (cap 1024 MB). Task gates stay at B1-B4.

## Acceptance
- [ ] `memgate --corpus full` reports B6 with a real measurement and PASS; a missing B6 measurement in the full corpus is a FAIL.
- [ ] Mutation proof: a cap of 200 MB and a baseline lowered by 20 % both fail; a B5 value of 980 MB prints the WARN.
- [ ] `selftest.py` covers the new `fullrun.py` step; `harness_check.py` passes; existing `tests/perf/memory` tests pass.
- [ ] Report `_workspaces/reports/T793-report.md` with exact `## Files changed`.

## Out of scope
- Changing any cap (needs an ADR amendment); editing `docs/` or `bootstrap/axiom0/`.

## Notes
- One B6 build took 13 to 18 min in the T790 measurements, small against a full run. It must not run at the same time as another
  heavy stage (AXS-MEM-009).

## Log
- 2026-12-22 created by architect (unblock-T558 cycle 2)
- 2026-12-22 09:15:18 started (attempt 1) T793-impl
- 2026-12-22 10:39:15 accepted by QA -> done
