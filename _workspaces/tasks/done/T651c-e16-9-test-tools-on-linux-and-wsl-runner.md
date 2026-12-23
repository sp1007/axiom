---
id: T651c
title: E16.9 — Test tools run on Linux; `axtest` runs Linux programs natively or through WSL
phase: P16-targets-platforms
owner: axiom-qa
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T650]
priority: 13
status: done
attempts: 1
paths: [tools/hostenv.py, tools/axtest.py, tools/axtest_cache.py, tools/memgate.py, tools/taskgate.py, tools/perf.py, tools/fuzz.py, tools/progfuzz.py, tools/gatecheck.py, tools/gen_selfhost_bundles.py, tools/tests/axtest, tools/tests/hostenv, tools/tests/memgate, tools/tests/taskgate, tests/README.md]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md, spec/decisions/ADR-0068-linux-host-first.md]
covers: [REQ-OWNER-015, REQ-OWNER-010]
started: 2026-12-23 14:38:43
finished: 2026-12-23 17:33:45
---
# T651c — E16.9 — Test tools run on Linux; `axtest` runs Linux programs natively or through WSL

## Goal
The same test commands work on Windows and Ubuntu, and a test can ask for a Linux program on either system.

## Scope
- New small module `tools/hostenv.py`: executable suffix, default compiler path (`build/axiomc2.exe` or `build/axiomc2`), peak memory and exit state of a child (Win32 calls or `os.wait4`), path form for `wsl.exe`, `run_target_program(target, path, args, env, cwd, stdin)`.
- `target: x86_64-linux` in a test: build with `--target`, run natively on Linux, through `wsl.exe --exec` on Windows, or report `SKIP (no Linux runner)`. Stdout, stderr and exit code are compared as for native tests. Environment variables of the test are passed through `WSLENV` or `env`.
- `python` as the first word of a `cmd:` line, and `python` started by an oracle, resolve to the running interpreter (`sys.executable`, a small directory put first on `PATH`), because Ubuntu has only `python3`.
- Remove fixed `.exe` names and `_handle` assumptions from the listed tools. No behaviour change on Windows.

## Acceptance
- [ ] `tools/tests/{axtest,hostenv,memgate,taskgate}` pass on Windows and, with `python3`, in WSL (stub compilers).
- [ ] A test with `target: x86_64-linux` whose stub compiler writes a small static ELF fixture runs through WSL: a wrong expected stdout and a wrong exit code both FAIL; without WSL it is SKIP, never PASS.
- [ ] A smoke run (`tests/smoke.list`) on Windows gives the same results as before.
- [ ] Task gate passes; build warning-free; archcheck clean; report `_workspaces/reports/T651c-report.md` with exact `## Files changed`.

## Out of scope
- Build scripts (T651a), board scripts (T651d), deciding which tests are Windows-only (T651i).
- Editing `docs/` or `bootstrap/axiom0/`.

## Notes
- Run Linux programs from Windows with `wsl.exe -d <distro> --exec <path>`, never `wsl.exe -- bash -c` (it expands `$` twice). Do not install packages in WSL: it has binutils and python3, but no gcc and no `python` command.
- Shell scripts in the tests use LF; the repository path contains a space on the main machine, so quote every path.

## Log
- 2026-12-23 created by architect (plan-linux-host-1223, ADR-0068)
- 2026-12-23 14:38:43 started (attempt 1) T651c-impl
- 2026-12-23 17:33:45 accepted by QA -> done
