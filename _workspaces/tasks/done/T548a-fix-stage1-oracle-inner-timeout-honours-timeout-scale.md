---
id: T548a
title: Fix — `stage1_oracle.py` inner axtest slices honour `--timeout-scale` (no fixed 300 s timeout)
phase: P13-low-level-systems-unsafe-frees
owner: axiom-qa
reviewer: axiom-architect
model: sonnet
gate_model: sonnet
depends: [T548]
priority: 30
status: done
attempts: 1
paths: [tests/selfhost/stage1/stage1_oracle.py]
locks: [tools/axtest.py]
spec: [spec/SPEC-20-selfhost.md, spec/decisions/ADR-0041-complete-suite-baseline-and-test-cache.md]
covers: [REQ-TST-089]
started: 2026-12-03 09:47:27
finished: 2026-12-03 11:10:03
---
# T548a — stage-1 oracle inner timeout follows `--timeout-scale`

## Goal
`selfhost/stage1/stage1_bootstrap.test` must not fail on a loaded machine because of a timeout inside the oracle that
the runner's `--timeout-scale` cannot extend. Found at the P11 gate (T311, Tier-2 run on `450e97ca`):
`stage1_oracle.py:554` runs its inner `axtest.py` slice (`run/drop/001..003.ax ui/parse parse/golden`) with a fixed
`timeout=300`; under 3 concurrent agents it raised `subprocess.TimeoutExpired` after 508 s of the test; alone it PASSes.
The QA rule "a timeout is re-run alone with `--timeout-scale 6`" cannot help because the scale never reaches the inner
call.

## Scope
- Make every fixed `timeout=` in `stage1_oracle.py` (line 554 and any other `run_cmd(..., timeout=N)`) scale with the
  runner's timeout scale. Mechanism: `tools/axtest.py` exports the active scale to child commands as the environment
  variable `AXTEST_TIMEOUT_SCALE` (float, default 1) — a two-line addition, hence the lock on `tools/axtest.py`; the
  oracle multiplies its timeouts by it. Document the variable in `tests/README.md` only if that file is not owned by
  an open task (otherwise note it in the report).
- Pass the scale through to the inner `axtest.py` slice (`--timeout-scale`) as well.
- A `TimeoutExpired` inside the oracle is reported as a clear one-line failure (`STAGE1 step4 timed out after N s
  (scale S)`) instead of a traceback.

## Acceptance
- [ ] `selfhost/stage1/stage1_bootstrap.test` PASS alone; PASS with `--timeout-scale 6` while another `-j 2` run executes.
- [ ] A tool self-test (or documented manual run) shows that `AXTEST_TIMEOUT_SCALE=0.001` makes the inner step fail
  with the one-line message (no traceback), proving the scale reaches the inner call.
- [ ] `tools/tests` self-tests of `axtest.py` still pass; `archcheck.py` clean.

## Out of scope
- Changing what the stage-1 parity oracle compares.

## Notes
- Evidence: `_workspaces/artifacts/T311-r2/chunk-s09.json` (record `tail`), `_workspaces/reports/T311-qa.md`.

## Log
- 2026-12-03 created by architect (T311 gate review, follow-up b)
- 2026-12-03 09:47:27 started (attempt 1) T548a-impl
- 2026-12-03 11:10:03 accepted by QA -> done
