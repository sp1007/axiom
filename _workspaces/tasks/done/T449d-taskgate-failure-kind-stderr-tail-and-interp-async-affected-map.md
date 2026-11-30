---
id: T449d
title: Gate tooling — taskgate records each failing result's kind (FAIL/TIMEOUT/CRASH) and stderr tail; affected_map maps compiler/interp to the async test groups
phase: P11-concurrency-async
owner: axiom-qa
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: []
priority: 30
status: done
attempts: 1
paths: [tools/taskgate.py, tools/tests/taskgate]
locks: [tools/affected_map.txt, tools/axtest.py]
spec: [spec/decisions/ADR-0041-complete-suite-baseline-and-test-cache.md, spec/decisions/ADR-0042-architect-inbox-1-baseline-admissions-and-followups.md]
covers: [REQ-TST-056, REQ-TST-057]
started: 2026-11-30 19:01:51
finished: 2026-11-30 21:55:42
---
# T449d — A failing gate id can be classified after the fact; interp changes select the async groups

## Why
- `_workspaces/reports/T428h-qa.md` (rebase round) and `T545-qa.md` F3: the taskgate log and `--json-out` keep only the
  failing ids, not the result kind (FAIL / TIMEOUT / CRASH / XPASS) or any output, so a one-off failure under load
  (`opt_loops_engine.test` in T545) cannot be classified later.
- `_workspaces/reports/T428k-qa.md`: `tools/affected_map.txt` maps `compiler/interp` only to `tests/run/basic`,
  `tests/run/intrinsics`, `tests/selfhost/interp`; the async lifecycle lives in the interpreter, yet `tests/run/async`,
  `tests/ui/async`, `tests/std/async`, `tests/conformance/p11/e11_4_async` and `e11_5_executors` had to be run by hand.

## Scope
1. `taskgate.py`: for every failing result (any state in `FAIL_STATES`), print and store in `--json-out`: id, mode, state,
   exit status, wall time, and the last 30 lines (max 4 KiB) of its stderr+stdout diff/output as `axtest.py --json`
   provides them (extend `axtest.py --json` with that tail if it does not carry it — `tools/axtest.py` is a lock).
   The human log shows a compact `FAILED <id> [<mode>] <state> (<secs>s)` line plus the indented tail.
2. `affected_map.txt`: add `tests/run/async tests/ui/async tests/conformance/p11/e11_4_async` to the `compiler/interp`
   row (and `tests/std/async`, `tests/conformance/p11/e11_5_executors` if the measured wall time of the row stays under
   ~20 min at `-j 2`; record the measurement in the report). `axtest_affected.py --check-map` passes.
3. Self-tests in `tools/tests/taskgate` for the new fields (a synthetic TIMEOUT and CRASH result).

## Acceptance
- [ ] `python tools/tests/taskgate/run_selftests.py` and `python tools/tests/axtest/run_selftests.py` pass;
      `axtest_affected.py --check-map` OK.
- [ ] A demo run (`taskgate --extra` with a deliberately failing scratch test) shows kind + tail in the log and the JSON.
- [ ] Report with an exact `## Files changed`.

## Log
- 2026-11-30 created by architect (`_workspaces/reports/triage-2026-11-30-followups.md`)
- 2026-11-30 19:01:51 started (attempt 1) T449d-impl
- 2026-11-30 21:55:42 accepted by QA -> done
