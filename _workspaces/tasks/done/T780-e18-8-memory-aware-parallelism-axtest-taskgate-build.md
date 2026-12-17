---
id: T780
title: E18.8 — Memory-aware parallelism in axtest, taskgate and the self-build tools
phase: P18-compiler-architecture-2-0
owner: axiom-qa
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: []
priority: 30
status: done
attempts: 1
paths: [tools/axtest.py, tools/axtest_cache.py, tools/taskgate.py, tools/bootstrap.py, tools/build_axiomc.py, tools/tests/memsched, tools/tests/axtest]
locks: []
spec: [spec/decisions/ADR-0064-compiler-memory-budget-streaming-pipeline.md, spec/SPEC-76-performance-contract.md]
covers: [REQ-OWNER-012, REQ-LNK-1060]
started: 2026-12-17 23:54:21
finished: 2026-12-18 03:54:16
---
# T780 — E18.8 — Memory-aware parallelism in axtest, taskgate and the self-build tools

## Goal
Owner requirement REQ-OWNER-012 / ADR-0064 D6: the harness must not start several multi-GB compiles at once
on a small machine. Today `tools/axtest.py` defaults to `-j min(8, cpus)` regardless of RAM, while one selfhost
test or self-build stage peaks at about 5 GB (ADR-0064 Context). This task makes parallelism memory-aware; it is the
first E18.8 task because it protects every later gate and full run.

## Scope
- `tools/axtest.py`: record each test's peak RSS (`max(PeakWorkingSetSize, PeakPagefileUsage)` of the compiler and
  of the test program, reuse `tools/bootstrap.py` `query_peak_memory_bytes`) next to its duration in the
  `axtest_cache` durations store; default `-j` = min(cpus, 8, floor(0.7 x available physical RAM at start / 1 GB)),
  at least 1; a memory-token scheduler: a test may start only when the sum of the recorded peaks of running tests plus
  its own recorded peak (unknown = 1 GB) stays below 0.8 x available RAM at start; a test whose recorded peak alone is
  above that budget runs alone. Explicit `-j N` stays an upper bound, not a promise. Print one line with the chosen
  `-j` and memory budget.
- `tools/taskgate.py`: default `-j` follows the same rule (keep `-j` override); the report states the effective `-j`.
- `tools/bootstrap.py` / `tools/build_axiomc.py`: heavy stages never run concurrently (assert and document); before a
  stage starts, if available RAM < (last recorded peak of that stage + 10 %), log `waiting for memory` and poll up to
  10 minutes, then proceed with a warning (never fail the build for this).
- Unit tests in `tools/tests/memsched` for the `-j` formula and the token scheduler (synthetic peaks, fake RAM).

## Acceptance
- [ ] `python tools/tests/memsched/...` unit tests pass: formula (8 GB free -> -j 5, 2 GB free -> -j 1, cpus cap),
  token scheduler never exceeds the budget on a synthetic set (one 5 GB + many 50 MB tests on 8 GB), oversize test runs alone.
- [ ] A real run `axtest.py tests/run/numeric` shows the chosen `-j`/budget line and stores `peak_mb` per id; a second
  run uses the stored peaks (shown in `--progress`).
- [ ] `build_axiomc.py --stage 3 --opt both` still passes (fixed point) and logs no concurrent heavy stage.
- [ ] Report contains a table: default `-j` chosen on this machine before/after and the per-test peak of the 5 heaviest ids.
- [ ] Full task gate passes in the snapshot; `_workspaces/reports/T780-report.md` with exact `## Files changed`.

## Out of scope
- Editing `docs/` or `bootstrap/axiom0/` (frozen at `axiom0-frozen`).
- Generated selfhost bundles (harness-owned; never list them).

## Notes
Epic E18.8 (ADR-0064). Measure heavy compiles one at a time (`-j 1`) and state machine load in the report.

## Log
- 2026-12-17 created by architect (ADR-0064, owner request: compiler memory)
- 2026-12-17 23:54:21 started (attempt 1) 
- 2026-12-18 03:54:16 accepted by QA -> done
