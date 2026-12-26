---
id: T651i
title: E16.9 — Test suite, task gate and task cycle work on Ubuntu (milestone M2)
phase: P16-targets-platforms
owner: axiom-qa
reviewer: axiom-architect
model: sonnet
gate_model: opus
depends: [T651h, T651c, T651d]
priority: 13
status: done
attempts: 1
paths: [tools/axtest.py, tools/hostenv.py, tools/taskgate.py, tools/gatecheck.py, tools/tests/axtest, tests/windows-only.list, tests/smoke.list, tests/README.md, _workspaces/baseline-failures.txt, .claude/agents/axiom-qa.md]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md, spec/decisions/ADR-0068-linux-host-first.md]
covers: [REQ-OWNER-015]
timeout_min: 300
started: 2026-12-26 09:38:52
finished: 2026-12-26 10:54:42
---
# T651i — E16.9 — Test suite, task gate and task cycle work on Ubuntu (milestone M2)

## Goal
A developer or agent can do a complete task on Ubuntu: edit, build, test, gate, accept.

## Scope
- `tests/windows-only.list`: patterns of tests that cannot run on Linux with the reason and, when Linux will support the feature, the task (`@link` to kernel32, PE structure, `std.sys.windows`, threads until T651j, fibers until T651k). `axtest` shows them as `SKIP (windows-only: <reason>)`. Tests that only build Windows files get `--target x86_64-windows` and run on Linux too.
- Every other failing test on Linux is fixed (test side) or reported with a cause and a proposed task; no silent entry in the list. The count of run, skipped and failed tests per directory goes into the report.
- `taskgate.py` picks the tests for the current system; the smoke list has enough tests that run on Linux.
- Rule for changes made on one system: the gate on Ubuntu runs the Linux tests and cross-builds the Windows smoke programs; a periodic full run on Windows stays required for tasks that touch `compiler/link`, `std/sys/windows` or the PE path. Write it in `axiom-qa.md` in a few lines.

## Acceptance
- [ ] On Ubuntu (WSL file system): complete non-selfhost suite with 0 unexplained failures; one sample task goes through `snapshot`, `taskgate.py`, and a dry run of `accept` in a scratch clone.
- [ ] On Windows: the same suite gives the same results as before the change.
- [ ] The number of skipped tests is printed at the end of a run, so that a too wide pattern is visible.
- [ ] Task gate passes; build warning-free; archcheck clean; report `_workspaces/reports/T651i-report.md` with exact `## Files changed`.

## Out of scope
- Implementing missing Linux features. `CLAUDE.md` (owner and orchestrator).
- Editing `docs/` or `bootstrap/axiom0/`.

## Notes
- Milestone M2: after this task development can move to Ubuntu.
- Run Linux programs from Windows with `wsl.exe -d <distro> --exec <path>`, never `wsl.exe -- bash -c` (it expands `$` twice). Do not install packages in WSL: it has binutils and python3, but no gcc and no `python` command.

## Log
- 2026-12-23 created by architect (plan-linux-host-1223, ADR-0068)
- 2026-12-26 07:49:38 started (attempt 1) T651i-impl
- 2026-12-26 09:38:23 requeue: restart (not charged: attempt refunded)
- 2026-12-26 09:38:52 started (attempt 1) T651i-impl
- 2026-12-26 10:54:42 accepted by QA -> done
