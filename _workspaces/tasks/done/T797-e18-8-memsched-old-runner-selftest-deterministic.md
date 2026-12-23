---
id: T797
title: E18.8 — memsched self-test of an old runner sharing the cache dir compares fixed data, not two memory measurements
phase: P18-compiler-architecture-2-0
owner: axiom-qa
reviewer: axiom-architect
model: sonnet
gate_model: sonnet
depends: [T794]
priority: 14
status: done
attempts: 1
paths: [tools/tests/memsched]
spec: [spec/decisions/ADR-0064-compiler-memory-budget-streaming-pipeline.md]
covers: []
started: 2026-12-23 07:49:37
finished: 2026-12-23 08:57:01
---
# T797 — E18.8 — deterministic memsched self-test for an old runner sharing the cache dir

## Goal
`test_pre_t780_runner_sharing_the_cache_dir_keeps_peaks` in `tools/tests/memsched/test_memsched_qa.py` gives the same result on every run. Until then every task
gate that selects memsched can exit 1.

## Cause (T794 engineer and QA, 2026-12-23)
The "old" runner is `git show HEAD:tools/axtest.py`. Since T780 is in HEAD, that runner records peaks too, so the test compares two measurements of the same programs
that differ by 0.1-0.2 MB. It failed 10 of 10 and 6 of 6 times with HEAD's tools.

## Scope
- Use a runner that really predates T780: a fixed commit, or a minimal fixture that rewrites `durations.json` and never writes `peaks.json`.
- Keep what the test protects: a runner without peak support, sharing the cache directory, does not lose or change `peaks.json`, and the new runner still reads the
  `durations.json` it rewrote. Do not replace the comparison with a tolerance.
- Look in the same directory for other tests that take `HEAD:` as "the old version" and fix them too.

## Acceptance
- [ ] `tools/tests/memsched/run_selftests.py` passes 10 times in a row, also with another build running on the machine.
- [ ] Mutation proof: when the old runner deletes or rewrites `peaks.json`, the test fails.
- [ ] Task gate passes. Report `_workspaces/reports/T797-report.md` with exact `## Files changed`.

## Out of scope
- `tools/axtest.py`, `tools/axtest_cache.py`. Editing `docs/` or `bootstrap/axiom0/`.

## Log
- 2026-12-23 created by the orchestrator from T794-qa.md round 1
- 2026-12-23 07:49:37 started (attempt 1) T797-impl
- 2026-12-23 08:57:01 accepted by QA -> done
