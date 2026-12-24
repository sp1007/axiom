---
id: T651m
title: E16.9 — Opening a file with an over-long Windows path is an error, not another file
phase: P16-targets-platforms
owner: axiom-stdlib
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T651l]
priority: 12
status: done
attempts: 1
paths: [std/sys/windows/io.ax, std/sys/windows/iocp.ax, std/sys/windows/fs.ax, std/sys/windows/process.ax, tests/std/long_paths, tests/selfhost/bundle_common.py]
spec: [spec/decisions/ADR-0068-linux-host-first.md]
covers: [REQ-OWNER-015]
started: 2026-12-24 11:50:18
finished: 2026-12-24 21:15:15
---
# T651m — E16.9 — Opening a file with an over-long Windows path is an error, not another file

## Goal
`std` never opens, creates or overwrites a file whose name is a cut form of the path that the program gave.

`__ax_host_open` (`std/sys/windows/io.ax`) and the open call in `std/sys/windows/iocp.ax` convert the path to a buffer of 1024 UTF-16 units with a loop that stops when the buffer is full, so
`fs.write` with a longer path can overwrite the file with the shorter name. T651l removed the same fault from `std/sys/windows/fs.ax` (reports `T651l-qa.md` F2, `T651l-report.md` Round 1).

## Scope
- Use the conversion of `std/sys/windows/fs.ax` as T651l left it (one shared function, no copy): a path that does not fit, holds a NUL byte or is not valid UTF-8 gives the same error kind there and here.
- Search `std/sys/windows` for every other fixed path buffer (`process.ax`: `GetModuleFileNameW` with 2048 units, arguments, environment, library loading) and give an error instead of a cut value.
- `__ax_host_write` (`io.ax`): output of more than 512 UTF-16 units to a real console must not leave its buffer; write in chunks (found by this task).
- Linux: confirm that no buffer cuts a path (`std/sys/linux`).
- Paths up to the limit work as before, also with non-ASCII names.

## Acceptance
- [ ] `tests/std/long_paths`: open, create, write, append and read with a path one unit above the limit give an error and change no file, in particular not the one with the cut name; paths at the limit work; the
      same for the asynchronous open; a surrogate pair at the cut. Shown to fail at HEAD.
- [ ] memgate passes without a baseline change; the task gate passes; report `_workspaces/reports/T651m-report.md` with exact `## Files changed`.

## Safety
- Tests work only in directories that they created themselves.

## Out of scope
- Longer paths through `\\?\` prefixes or heap buffers (propose it in the report if it is cheap), `docs/`, `bootstrap/axiom0/`.

## Log
- 2026-12-24 created by orchestrator (T651l report round 1)
- 2026-12-24 11:50:18 started (attempt 1) T651m-impl
- 2026-12-24 orchestrator: needs `utf8_to_wpath` public and strict (G1, fs.ax) and G2 (process.ax) of the report: paths are added after T651e; console write added to the scope
- 2026-12-24 orchestrator: T651e is in HEAD; fs.ax and process.ax added to paths (G1, G2)
- 2026-12-24 orchestrator: tests/selfhost/bundle_common.py added to paths (G3, needed for the self-build)
- 2026-12-24 21:15:15 accepted by QA -> done
