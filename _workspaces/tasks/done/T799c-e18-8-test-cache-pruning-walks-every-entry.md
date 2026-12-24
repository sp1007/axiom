---
id: T799c
title: E18.8 — The test runner walks every entry of its result cache on each run (minutes on a busy disk)
phase: P18-compiler-architecture-2-0
owner: axiom-qa
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T799a]
priority: 10
status: done
attempts: 1
paths: [tools/axtest_cache.py, tools/axtest.py, tools/tests/axtest]
spec: [spec/SPEC-76-performance-contract.md]
covers: [REQ-OWNER-012]
started: 2026-12-24 09:46:33
finished: 2026-12-24 11:49:28
---
# T799c — E18.8 — The test runner walks every entry of its result cache on each run (minutes on a busy disk)

## Goal
A run of `tools/axtest.py` spends time on its tests, not on its cache. Facts (2026-12-24): `ResultCache.prune` (`tools/axtest_cache.py`, called at the end of every run, `tools/axtest.py:2111`) does `os.walk` and
`stat` over all of `_workspaces/artifacts/axtest-cache/entries`. There are more than 56892 files (about 3 KB each; the count was cut off after 32 s) for a limit of 1 GiB. T799a-qa: 8 tests of 2 to 7 s each took
7 min 56 s; another run printed 8 PASS and then spent over 9 minutes before its summary. All gates and all agents share this cache.

## Scope
- Measure first, on an idle and on a busy disk: lookup, store, `deps-index`, `durations.json`, prune, start-up.
- Prune only when it is due (for example after a number of stored bytes or once a day), with a recorded total instead of a walk, in bounded time per run, and never by two runs at once.
- Entries of compilers that no longer exist (the key contains the compiler's hash) are the bulk after some days: drop them first, keep those of the last builds. Consider fewer, larger files if the measurement asks for it.
- The meaning of a hit does not change: exact inputs as today; a missing, damaged or half-written index costs time, never a wrong hit.
- A command that shows the size and empties the cache; one line in the skill text can be proposed in the report.

## Acceptance
- [ ] A run of one cached test with a cache of 300000 entries (synthetic, in a directory of its own) needs less than 3 s more than with an empty cache; numbers before and after in the report.
- [ ] Tests: limit respected over many runs, two runs at the same time, killed during prune, damaged index, old cache directories are taken over or dropped cleanly.
- [ ] All cache tests (`tests/driver/dep_file/qa_cache_e2e_*`, `cache_g2`, runner self-tests) pass unchanged; same hits and misses for a sample of 50 ids before and after.
- [ ] Task gate passes; report `_workspaces/reports/T799c-report.md` with exact `## Files changed`.

## Safety
- Other agents use the shared cache all the time: develop with `--cache-dir` (or the like) on a private copy; do not empty the shared one.

## Out of scope
- The compiler's own build cache; the affected-test selection.

## Log
- 2026-12-24 created by orchestrator (T799a-qa round 1, measured)
- 2026-12-24 09:46:33 started (attempt 1) T799c-impl
- 2026-12-24 11:49:28 accepted by QA -> done
