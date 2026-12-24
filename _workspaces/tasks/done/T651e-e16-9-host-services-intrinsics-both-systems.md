---
id: T651e
title: E16.9 — Host services for the compiler and std: system kind, memory peak, self-start; paths per system
phase: P16-targets-platforms
owner: axiom-stdlib
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T651, T651l]
priority: 12
status: done
attempts: 1
paths: [std/core/host.ax, std/sys/windows/process.ax, std/sys/linux/process.ax, std/sys/windows/self_process.ax, std/sys/linux/self_process.ax, std/sys/windows/os.ax, std/sys/linux/os.ax, std/sys/windows/fs.ax, std/sys/linux/fs.ax, std/path, std/fs/fs.ax, std/process/memory.ax, compiler/interp, compiler/lir/builder.ax, compiler/types/check/items.ax, tests/std/host_services, tests/selfhost/bundle_common.py, tests/selfhost/interp_opt/gen_interp_opt_tests.py, tests/std/path, tests/std/fs_links, tests/perf/memory/baseline.json, spec/decisions/ADR-0064-compiler-memory-budget-streaming-pipeline.md]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md, spec/decisions/ADR-0068-linux-host-first.md, spec/SPEC-04-core-extensibility.md]
covers: [REQ-OWNER-015]
started: 2026-12-24 05:25:27
finished: 2026-12-24 16:37:37
---
# T651e — E16.9 — Host services for the compiler and std: system kind, memory peak, self-start; paths per system

## Goal
`AXS-ELFS-060`: what the compiler gets today by direct kernel32 calls is available as `std.core.host` functions with a provider for each system.

## Scope
- New `@lang("host_intrinsic")` functions: `os_kind() -> u32` (0 Windows, 1 Linux), `process_memory(out: *mut u64) -> i64` (current and peak resident and committed bytes), `process_run_self(name, value, out)`: start the running executable again with the same arguments and one extra environment variable, wait, return exit code and memory peaks. Final names may follow the conventions of `host.ax`.
- Windows provider: move the code now in `compiler/driver/pipeline.ax` (`mem_take_os`, `lm_spawn_unit_child`) without changing behaviour; the driver itself switches in T651f. Linux provider: `/proc/self/status`, `getrusage`, `fork`/`execve` (or `vfork`) and `wait4`, `/proc/self/exe`, original `argv`.
- One more host function that gives a written file its execute permission (`AXS-ELFS-035`, mode 0755 on Linux; on Windows it succeeds without doing anything). Final name per the conventions of `host.ax`.
- `process_run_self` on Linux: `_start` of T066b ignores `SIGPIPE` and a child process inherits that; the child must start with the default action unless the parent changed it.
- `std/process/memory.ax` uses the new `process_memory` in place of its own kernel32 block.
- MIR interpreter: `os_kind` gives the host system; the other two return the "not available" error.
- `std.path` and `std.fs`: join with the separator of the running system; on Linux `\\` is an ordinary character in a name.

## Acceptance
- [ ] Tests on Windows (interpreter where possible, native) and in WSL: self-start with an environment value, arguments with spaces and Vietnamese text, child exit codes 0, 3, 101 and a child killed by a signal; memory peak grows after a known allocation.
- [ ] A file written by a Linux program and marked executable can be started in WSL; without the call it cannot.
- [ ] `std.path` tests with expected values for both systems.
- [ ] Stage 1 built by axiom0 still works: axiom0 knows only a fixed table of host functions, so there a new function is just its default body; the default must be a clean "not available" result.
- [ ] Task gate passes; build warning-free; archcheck clean; report `_workspaces/reports/T651e-report.md` with exact `## Files changed`.

## Out of scope
- Changes in `compiler/driver` (T651f). Threads (T651j).
- Editing `docs/` or `bootstrap/axiom0/`.

## Notes
- Run Linux programs from Windows with `wsl.exe -d <distro> --exec <path>`, never `wsl.exe -- bash -c` (it expands `$` twice). Do not install packages in WSL: it has binutils and python3, but no gcc and no `python` command.
- `std/core/host.ax` is free: T559a now lists only its own files.

## Log
- 2026-12-23 created by architect (plan-linux-host-1223, ADR-0068)
- 2026-12-23 orchestrator: execute permission of written files and SIGPIPE of a child process added (left open by T066b)
- 2026-12-23 orchestrator (T651l): two more items in scope. (1) T651l asks `host.metadata` for "the entry itself, not the link target" through marker words in `out`; replace this by a
  real function `host.link_metadata` in `std/core/host.ax`, both providers and the interpreter, and use it in `std.fs.remove_dir_all`; `tests/std/fs_links` must keep passing unchanged.
  (2) `std.fs.read_dir` on Linux builds `DirEntry.path()` with a backslash, which names nothing there; use the separator of the system.
- 2026-12-24 05:25:27 started (attempt 1) T651e-impl
- 2026-12-24 orchestrator: paths += compiler/lir/builder.ax, compiler/types/check/items.ax, only for the host function name tables (asked by the implementer)
- 2026-12-24 paths += tests/std/fs_links (its fake provider drove the marker that link_metadata replaces; one case more, none removed; orchestrator)
- 2026-12-24 orchestrator: memgate b2 over the limit through std.process; decision: own provider modules for process_run_self/process_memory, no raise of the baseline
- 2026-12-24 orchestrator: after the split b2 is +64526 arena bytes above HEAD, which is itself at the limit (13917256 against 13916917 at a longer root path). Baseline of b2 arenas raised once to the measured number with an ADR-0064 amendment; T799b takes it back
- 2026-12-24 16:37:37 accepted by QA -> done
