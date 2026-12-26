---
id: T651j
title: E16.9 — Linux threads, futex and `thread_local`
phase: P16-targets-platforms
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T651b]
priority: 60
status: done
attempts: 1
paths: [std/sys/linux/thread.ax, std/sys/linux/heap.ax, compiler/elf/image.ax, compiler/elf/start.ax, compiler/target/x64/encode.ax, compiler/driver/target_linux.ax, compiler/driver/pipeline.ax, tests/run/linux_threads]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md, spec/decisions/ADR-0068-linux-host-first.md, spec/SPEC-32-threads-sync.md]
covers: [REQ-OWNER-015]
timeout_min: 300
started: 2026-12-26 21:49:30
finished: 2026-12-27 04:15:20
---
# T651j — E16.9 — Linux threads, futex and `thread_local`

## Goal
`std.thread`, `std.sync`, channels and `thread_local` work in Linux programs.

## Scope
- Provider of `AXS-ELFS-047`: `clone` with own stack and guard page, join, detach, futex wait and wake, sleep, yield, id.
- Thread-local data: `PT_TLS`, thread control block set with `arch_prctl(ARCH_SET_FS)` for the main thread and `CLONE_SETTLS` for others, access through `fs:` in place of the Windows `gs:[0x58]` sequence.
- Make the heap provider safe for several threads. Free the thread stack only after the kernel has finished with it.
- Remove these entries from the rejection list (`AXS-ELFS-058`).

## Acceptance
- [ ] The thread, sync, channel and thread-local tests of the suite that do not use Windows functions pass with `target: x86_64-linux`, at `-O0` and `-O1`, 50 times in a row for the stress tests.
- [ ] A heap stress test with 8 threads checks contents; no leak of thread stacks after 10,000 short threads.
- [ ] Windows output unchanged.
- [ ] Task gate passes; build warning-free; archcheck clean; report `_workspaces/reports/T651j-report.md` with exact `## Files changed`.

## Out of scope
- Fibers (T651k), `aio_*` (T941).
- Editing `docs/` or `bootstrap/axiom0/`.

## Notes
- Run Linux programs from Windows with `wsl.exe -d <distro> --exec <path>`, never `wsl.exe -- bash -c` (it expands `$` twice). Do not install packages in WSL: it has binutils and python3, but no gcc and no `python` command.

## Log
- 2026-12-23 created by architect (plan-linux-host-1223, ADR-0068)
- 2026-12-26 20:27:28 started (attempt 1) T651j-impl
- 2026-12-26 20:58:15 requeue:  (not charged: attempt refunded)
- 2026-12-26 21:49:30 started (attempt 1) T651j-impl
- 2026-12-27 04:15:20 accepted by QA -> done
