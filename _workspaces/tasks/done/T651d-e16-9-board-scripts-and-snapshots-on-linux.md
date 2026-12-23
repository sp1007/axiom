---
id: T651d
title: E16.9 — Board scripts, snapshots and hooks run on Linux
phase: P16-targets-platforms
owner: axiom-qa
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T650]
priority: 14
status: done
attempts: 1
paths: [.claude/skills/axiom-tasks/scripts, .claude/hooks/guard.py, .claude/skills/axiom-tasks/SKILL.md, .claude/skills/axiom-testing/SKILL.md, .claude/skills/axiom-compiler/SKILL.md, tools/ci.sh, tools/archcheck.py]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md, spec/decisions/ADR-0068-linux-host-first.md]
covers: [REQ-OWNER-015]
started: 2026-12-24 01:35:29
finished: 2026-12-24 05:56:59
---
# T651d — E16.9 — Board scripts, snapshots and hooks run on Linux

## Goal
`taskctl`, `harness_check`, `reqcov`, `selftest`, `overdue`, `fullrun`, `autopilot` and the snapshot worktrees behave the same on Ubuntu.

## Scope
- Run every script on a fresh clone inside the WSL file system (a temporary directory, deleted afterwards) and fix what differs: case-sensitive paths, `/` against `\\`, `git worktree` paths recorded by the other system, file locks, process identity (`claude.exe` pid), time zones, `bash.exe` search, executable names in printed commands.
- Commands in the skills use forward slashes and `python`, and name `build/axiomc2` with "`.exe` on Windows" once, not in every line.
- A board opened on Linux after use on Windows (and the reverse) has no stale lock or worktree problem: `recover` and `snapshot` explain or repair it.

## Acceptance
- [ ] `selftest.py` passes completely on Windows and in WSL (`python3`); `harness_check.py`, `reqcov.py --strict`, `taskctl.py validate`, `taskctl.py next` give the same output on both.
- [ ] `taskctl.py snapshot` followed by `--remove` works in the WSL clone.
- [ ] Task gate passes; build warning-free; archcheck clean; report `_workspaces/reports/T651d-report.md` with exact `## Files changed`.

## Out of scope
- `.claude/settings.json` and `CLAUDE.md` (owner and orchestrator only). Test tools (T651c).
- Editing `docs/` or `bootstrap/axiom0/`.

## Notes
- Run Linux programs from Windows with `wsl.exe -d <distro> --exec <path>`, never `wsl.exe -- bash -c` (it expands `$` twice). Do not install packages in WSL: it has binutils and python3, but no gcc and no `python` command.
- Never run these trials against the main tree or its worktrees.
- The scripts are used by the running autopilot: keep each commit state usable, and do not change output formats that other scripts parse.

## Log
- 2026-12-23 created by architect (plan-linux-host-1223, ADR-0068)
- 2026-12-24 01:35:29 started (attempt 1) T651d-impl
- 2026-12-24 05:56:59 accepted by QA -> done
