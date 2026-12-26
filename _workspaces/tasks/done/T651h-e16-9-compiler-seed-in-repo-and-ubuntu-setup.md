---
id: T651h
title: E16.9 — First compiler on a clean Ubuntu machine: verified seed in the repository and setup steps
phase: P16-targets-platforms
owner: axiom-qa
reviewer: axiom-architect
model: sonnet
gate_model: opus
depends: [T651g]
priority: 13
status: done
attempts: 1
paths: [bootstrap/seed, tools/build_axiomc.py, tools/tests/build_axiomc, README.md, .gitattributes]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md, spec/decisions/ADR-0068-linux-host-first.md]
covers: [REQ-OWNER-015, REQ-OWNER-014]
started: 2026-12-26 05:47:11
finished: 2026-12-26 07:49:02
---
# T651h — E16.9 — First compiler on a clean Ubuntu machine: verified seed in the repository and setup steps

## Goal
`git clone`, then `python tools/build_axiomc.py`: nothing else is needed on Ubuntu.

## Scope
- `bootstrap/seed/axiomc-x86_64-linux.xz` and `bootstrap/seed/seed.json` (source commit, SHA-256 of the unpacked file, sizes, exact build commands). Build it from a commit that is already on the branch. Mark `*.xz` as binary.
- `build_axiomc.py`: unpack into the build directory, check the hash before the first run, refuse a wrong hash with a clear message. `--verify-seed` (Windows): check out the recorded commit in a temporary worktree, run the axiom0 chain and the cross-build, compare hashes. `--refresh-seed`: write both files anew.
- `bootstrap/seed/README.md`: what the file is, when it is renewed (only when the old seed cannot compile the current source, or has a bug; never per task), how to verify it, what to do without it (build `build/linux/axiomc` on Windows and pass `--seed`).
- README.md: a short section "Ubuntu" with the package line (`git python3 python-is-python3 binutils`), clone, build, first program, tests. The commands are the same as in the Windows part; mention only real differences. Correct the statement that Windows is the only target.

## Acceptance
- [ ] In a fresh clone in a new WSL directory, using only the README steps: compiler built, B = C, `Xin chào thế giới` built and run without options. Copy of the terminal output in the report.
- [ ] `--verify-seed` reproduces the hash on Windows.
- [ ] A changed byte in the `.xz` or the unpacked file is refused.
- [ ] Task gate passes; build warning-free; archcheck clean; report `_workspaces/reports/T651h-report.md` with exact `## Files changed`.

## Out of scope
- Release archives and CI (T066a). Changing `bootstrap/axiom0`.
- Editing `docs/` or `bootstrap/axiom0/`.

## Notes
- Installing packages in WSL is not part of the task. If `python` is missing, use `python3` for the trial and say so.
- Run Linux programs from Windows with `wsl.exe -d <distro> --exec <path>`, never `wsl.exe -- bash -c` (it expands `$` twice). Do not install packages in WSL: it has binutils and python3, but no gcc and no `python` command.

## Log
- 2026-12-23 created by architect (plan-linux-host-1223, ADR-0068)
- 2026-12-26 05:47:11 started (attempt 1) T651h-impl
- 2026-12-26 07:49:02 accepted by QA -> done
