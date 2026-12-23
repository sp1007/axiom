---
id: T651a
title: E16.9 — `tools/build_axiomc.py` and `tools/bootstrap.py` run on Linux and build for a chosen target
phase: P16-targets-platforms
owner: axiom-qa
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T651c]
priority: 13
status: done
attempts: 1
timeout_min: 480
paths: [tools/bootstrap.py, tools/build_axiomc.py, tools/tests/build_axiomc]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md, spec/decisions/ADR-0068-linux-host-first.md]
covers: [REQ-OWNER-015]
started: 2026-12-23 17:35:02
finished: 2026-12-24 01:12:03
---
# T651a — E16.9 — `tools/build_axiomc.py` and `tools/bootstrap.py` run on Linux and build for a chosen target

## Goal
The build command is the same on Windows and Ubuntu: `python tools/build_axiomc.py`.

## Scope
- Use `tools/hostenv.py` (T651c) for the executable suffix, child peak memory and default paths. On Linux the results are `build/axiomc` and `build/axiomc2` (no suffix).
- On Linux there is no axiom0 stage: the chain is seed -> A -> B -> C with B = C (the existing `--seed` path). Look for the seed in this order: `--seed`, a cached earlier build, `bootstrap/seed` (unpack with `lzma`, check the hash; the file arrives with T651h, so test with a fixture).
- New option `--target x86_64-linux`: on Windows, after the normal chain, build the Linux compiler with `axiomc2 --target x86_64-linux` into `build/linux/axiomc`.
- Free-memory check, memory limit and process cleanup work without Win32 job objects. PATH stripping works without MSYS.
- The Windows chain and its outputs do not change.

## Acceptance
- [ ] Unit tests with stub compilers run on Windows and in WSL with `python3`: order of seeds, wrong hash refused, fixed-point mismatch reported, peak memory above zero, no `.exe` in Linux names.
- [ ] `python tools/build_axiomc.py --out build-x --stage 3` on Windows ends with the same hashes as before the change.
- [ ] Task gate passes; build warning-free; archcheck clean; report `_workspaces/reports/T651a-report.md` with exact `## Files changed`.

## Out of scope
- The bundle text for a Linux target (T651f), a real Linux build (T651g), publishing the seed (T651h).
- Editing `docs/` or `bootstrap/axiom0/`.

## Notes
- T796 also edits these files and waits for others; the scheduler keeps them apart.
- Run Linux programs from Windows with `wsl.exe -d <distro> --exec <path>`, never `wsl.exe -- bash -c` (it expands `$` twice). Do not install packages in WSL: it has binutils and python3, but no gcc and no `python` command.

## Log
- 2026-12-23 created by architect (plan-linux-host-1223, ADR-0068)
- 2026-12-23 17:35:02 started (attempt 1) T651a-impl
- 2026-12-24 01:12:03 accepted by QA -> done
