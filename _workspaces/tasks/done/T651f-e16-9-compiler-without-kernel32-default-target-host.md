---
id: T651f
title: E16.9 — The compiler has no direct kernel32 calls; the default target is the host; the compiler bundle has a target
phase: P16-targets-platforms
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T651b, T651e]
priority: 12
status: done
attempts: 1
paths: [compiler/driver/pipeline.ax, compiler/driver/opts.ax, compiler/driver/target_linux.ax, tests/selfhost/bundle_common.py, tests/selfhost/driver, tests/selfhost/obj_link_driver, tests/driver/default_target, tools/bootstrap.py, tests/perf/memory/stage1_stubs.txt, tools/tests/build_axiomc/test_t651a.py]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md, spec/decisions/ADR-0068-linux-host-first.md]
covers: [REQ-OWNER-015, REQ-OWNER-014, REQ-OWNER-012]
timeout_min: 300
started: 2026-12-25 05:19:13
finished: 2026-12-26 02:23:15
---
# T651f — E16.9 — The compiler has no direct kernel32 calls; the default target is the host; the compiler bundle has a target

## Goal
The compiler source can be compiled for Linux, and commands need no `--target` on either system.

## Scope
- Replace the `extern "system"` block and its users in `pipeline.ax` by the host functions of T651e (`--mem-report`, `--low-memory` children).
- In the text bundle, the new host functions must reach their provider also when axiom0 compiles Stage 1 (it does not know them): let the bundle generator give them a body that calls `__ax_host_<name>`, so that `--low-memory` in `axiomc1` keeps working.
- Default target = host (`AXS-ELFS-059`); `run` with a target that this host cannot run is refused with the path of the built file.
- `bundle_common.build_prelude_text(target)`: Windows or Linux provider set. The Windows bundle text must not change in meaning, and the self-build stays within the memory budgets.
- Search `compiler/` for other host assumptions that affect Linux: path splitting, `.exe` names, hard-coded `x86_64-windows` where the current target or host is meant. Fix those in the listed files, report the others with file and line.

- An executable written on a Linux host gets mode 0755 through the host function of T651e (`AXS-ELFS-035`); `chmod +x` by hand is not needed.

## Acceptance
- [ ] No `extern "system"` remains in `compiler/`; axiom0 -> axiomc1 -> axiomc2 -> axiomc3 fixed point, also with `--low-memory`; `--mem-report` prints the same fields.
- [ ] `axiomc2 build <linux bundle> --target x86_64-linux` on Windows writes an ELF compiler that prints its version and compiles and runs `Xin chào thế giới` inside WSL without any option.
- [ ] Tests for the default target and the refusal of `run`.
- [ ] Task gate passes; build warning-free; archcheck clean; report `_workspaces/reports/T651f-report.md` with exact `## Files changed`.

## Out of scope
- The fixed point on Linux (T651g).
- Editing `docs/` or `bootstrap/axiom0/`.

## Notes
- Run Linux programs from Windows with `wsl.exe -d <distro> --exec <path>`, never `wsl.exe -- bash -c` (it expands `$` twice). Do not install packages in WSL: it has binutils and python3, but no gcc and no `python` command.

## Log
- 2026-12-23 created by architect (plan-linux-host-1223, ADR-0068)
- 2026-12-23 orchestrator: execute permission of output files added (left open by T066b)
- 2026-12-25 05:19:13 started (attempt 1) T651f-impl
- 2026-12-25 orchestrator: tools/bootstrap.py is being changed by T799n; touch it only after T799n is accepted (a message will say so)
- 2026-12-25 orchestrator: tools/bootstrap.py taken out of paths until T799n is accepted (patch in the report meanwhile)
- 2026-12-25 orchestrator: T799n accepted, tools/bootstrap.py is back in paths
- 2026-12-25 orchestrator: added tests/perf/memory/stage1_stubs.txt (stub 259 is needed now) and test_t651a.py
- 2026-12-26 02:23:15 accepted by QA -> done
