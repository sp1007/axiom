---
id: T449g
title: Gate tooling — taskgate lists the SKIP ids (with reason) per part in its JSON and markdown summary
phase: P11-concurrency-async
owner: axiom-qa
reviewer: axiom-architect
model: sonnet
gate_model: sonnet
depends: []
priority: 30
status: done
attempts: 1
paths: [tools/tests/taskgate, tools/taskgate.py]
locks: []
spec: [tasks/0361]
covers: [REQ-TST-056, REQ-TST-057]
started: 2026-12-09 15:44:29
finished: 2026-12-09 16:18:32
---
# T449g — taskgate itemises SKIP ids

## Goal
A QA gate file can name every test that was skipped. Today `tools/taskgate.py` only counts SKIP per part
(`part_counts`), so a QA reviewer cannot tell which ids were skipped or why (T473b QA follow-up 3).

## Scope
- `tools/taskgate.py`: add to the `--json-out` summary a `skipped` list per part and a deduplicated total. Each
  entry is `{"id", "mode", "reason"}`, where the reason is the runner's skip reason (`requires:` not met,
  excluded mode, `--exclude-requires`, ...). Sort the lists so the output is deterministic.
- The markdown summary gets a short "Skipped" section: ids grouped by reason, truncated after 50 entries with a
  count of the rest.
- The existing fields and the counts keep their names and values.

## Acceptance
- [ ] `tools/tests/taskgate` self-tests cover:
  - a fake result set with SKIPs in two parts produces the expected sorted `skipped` lists and reasons;
  - the counts are unchanged;
  - a run without SKIPs gives empty lists.
- [ ] `python tools/tests/taskgate/run_selftests.py` and
  `python tools/axtest.py tools` pass; `archcheck.py` is clean.
- [ ] Report `_workspaces/reports/T449g-report.md` with exact `## Files changed`.

## Out of scope
- Changing which tests are skipped, and changes to the gate policy.

## Notes
- Small tooling task. `tools/taskgate.py` is shared harness code, so it is in `locks:`.

## Log
- 2026-12-09 created by architect (T473b QA follow-up 3, optional)
- 2026-12-09 15:44:29 started (attempt 1) 
- 2026-12-09 16:18:32 accepted by QA -> done
