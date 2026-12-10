---
id: T473e
title: Harness — taskgate prints live progress (planned set, ETA, per-test completion heartbeat) instead of staying silent for hours
phase: P12-numeric-floating-point-simd
owner: axiom-qa
reviewer: axiom-architect
model: sonnet
gate_model: sonnet
depends: []
priority: 120
status: done
attempts: 1
paths: [tools/taskgate.py, tools/axtest.py, tools/tests/taskgate, tools/tests/axtest]
locks: []
spec: [spec/ROADMAP.md, tasks/0361]
covers: [REQ-TST-072]
started: 2026-12-10 14:44:58
finished: 2026-12-10 15:35:09
---
# T473e — Live progress for `taskgate`

## Goal
`python tools/taskgate.py --task <ID>` shows what it is doing while it runs. Today it captures the single
`axtest.py --json` run and prints nothing until the end. On a change set that reaches the closure of the whole
selfhost suite this takes over 2 hours, and QA has to split the run by hand to see progress (T473d QA
§Follow-ups 5). The main cause of the oversized affected sets, `tests/selfhost/generated-files.txt` in the change
set, was fixed in 3737aadc. This task makes the remaining long gates observable.

## Scope
- Before the axtest run, taskgate prints the planned set to stderr: counts per part (own, affected, smoke), how many
  of them are `selfhost/**` ids, and an ETA from the axtest duration store used for longest-first scheduling
  (`unknown` when there is no history).
- During the run, taskgate streams progress to stderr without changing the JSON on stdout. Add an axtest flag
  `--progress` that writes one line per completed test to stderr, `[k/N] STATE id (secs)`, even without `-v`.
  Taskgate passes `--progress` and forwards those lines live (read the child's stderr incrementally, keep the
  captured copy for the report). Add a heartbeat line after 300 s without a completion: `still running: <ids in
  flight>`.
- Keep axtest's longest-first order. Running selfhost ids last would make the wall time longer. Its only benefit
  was early feedback, and the progress stream already gives that.
- `--progress` off (the default) leaves axtest output byte-identical, and the taskgate markdown/JSON report is
  unchanged apart from a new `planned` line.

## Acceptance
- [ ] `tools/tests/taskgate`: a self-test with the stub compiler (`--exe-suffix` hook) shows the planned-set line,
  one `[k/N]` line per test in completion order, and an unchanged JSON document. A test with a forced slow stub
  shows a heartbeat line (use a short heartbeat interval through a hidden option or environment variable).
- [ ] `python tools/axtest.py --progress -j 2 run/basic` prints `[k/N]` lines on stderr. Without `--progress` the
  stdout/stderr of the same run is unchanged (compare with a run on HEAD).
- [ ] The self-tests under `tools/tests/taskgate`, `tools/tests/axtest` and `tools/tests/gatecheck` (their
  `run_selftests.py`) pass, and so does `python .claude/skills/axiom-tasks/scripts/selftest.py`.
- [ ] Report `_workspaces/reports/T473e-report.md` with an exact `## Files changed`.

## Out of scope
- Changing what the gate selects (affected/smoke rules); caching; `fullrun.py`.

## Notes
- Source: `_workspaces/reports/T473d-qa.md` §Follow-ups 5.
- `tools/axtest.py` is shared by every QA run. Keep the change additive behind the flag.

## Log
- 2026-12-10 created by architect (triage of T473d QA follow-ups)
- 2026-12-10 14:44:58 started (attempt 1) 
- 2026-12-10 15:35:09 accepted by QA -> done
