---
id: T799a
title: E18.8 — `qa_cache_e2e_*` tests fail on a busy machine because of the default 10 s limit
phase: P18-compiler-architecture-2-0
owner: axiom-qa
reviewer: axiom-architect
model: sonnet
gate_model: sonnet
depends: []
priority: 12
status: done
attempts: 1
paths: [tests/driver/dep_file]
spec: [spec/SPEC-76-performance-contract.md]
covers: [REQ-OWNER-012]
started: 2026-12-24 05:57:37
finished: 2026-12-24 08:07:37
---
# T799a — E18.8 — `qa_cache_e2e_*` tests fail on a busy machine because of the default 10 s limit

## Goal
The tests `tests/driver/dep_file/qa_cache_e2e_*.test` each start the runner several times, but use the default limit of 10 s. Under load they time out at 10 to 11 s (six of them in the
T558a gate, two in earlier gates) and pass alone. Every such gate needs a rerun by hand.

## Scope
- Give each of these tests an explicit `timeout:` with a generous margin over its time on a loaded machine (other `cmd:` tests use 60 or 120). Check the inner time limits of `qa_cache_e2e.py` too.
- Look for other `cmd:` tests under `tests/driver` that start the runner or a compiler several times with the default limit and took more than 5 s in a recent gate log; do the same.

## Acceptance
- [ ] The tests pass alone and while two compiler builds run beside them. Expectations are unchanged: a wrong result still fails (one mutation).
- [ ] A hanging child still ends as TIMEOUT.
- [ ] Task gate passes; report `_workspaces/reports/T799a-report.md` with exact `## Files changed`.

## Out of scope
- The default limit of the runner; the runner itself.

## Log
- 2026-12-24 created by orchestrator (gates of T528a and T558a)
- 2026-12-24 05:57:37 started (attempt 1) T799a-impl
- 2026-12-24 08:07:37 accepted by QA -> done
