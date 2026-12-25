---
id: T799m
title: E18.8 — A program linked by GNU ld crashes after unwinding through frames with inline asm; two host providers missing in the oracle
phase: P18-compiler-architecture-2-0
owner: axiom-backend
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T799k, T651e]
priority: 10
status: done
attempts: 1
paths: [compiler/target/x64/frame.ax, compiler/obj, compiler/link, tests/link/dll, tests/run/tls_clobber]
spec: [spec/SPEC-76-performance-contract.md]
covers: [REQ-OWNER-006]
started: 2026-12-25 01:17:35
finished: 2026-12-25 09:26:43
---
# T799m — E18.8 — A program linked by GNU ld crashes after unwinding through frames with inline asm; two host providers missing in the oracle

## Goal
Sweep 16 (`b002fc69`): `tests/link/dll/gnu_ld_run.test` fails, also alone: 2 of 1568 programs. Find the root cause of the crash and remove it; make the test complete again.

## Scope
1. `tests/run/tls_clobber/qa_asm_unwind_realign.ax` (`--panic unwind`): the image linked by our linker exits 0, the one linked by GNU ld from the same `prog.obj` ends with an access violation (0xC0000005) after the line `20`,
   that is after the first unwound panic. Decide with evidence whether the compiler (unwind data, realigned frame, saved registers, `.pdata`/`.xdata` or their relocations in the object), the runtime object, or only the way the test links is wrong.
   If the object or the generated code is wrong, our own images are wrong too and only pass by luck: show a program that fails with our linker as well, or show why it cannot.
2. `tests/run/mem_report/process_memory.ax`: `undefined reference` to `__ax_host_os_kind` and `__ax_host_process_memory`. The oracle packs `axiom_host_rt.lib` from a fixed list (`provider_specs`) without `std/sys/windows/os.ax` and `self_process.ax` (new in T651e).
   Make the list impossible to forget: derive it from the directory or fail with a clear message.

## Acceptance
- [ ] The report names the root cause of 1 with evidence from a debugger or from the bytes, not a guess; a regression test fails before and passes after the fix.
- [ ] `tests/link/dll/gnu_ld_run.test` passes with all programs; no program is removed from it or skipped.
- [ ] If generated code or objects change: `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`, memgate PASS.
- [ ] Task gate passes; report `_workspaces/reports/T799m-report.md` with exact `## Files changed`.

## Notes
- Evidence (orchestrator, compiler `build-snap-fullrun-16/build/axiomc2.exe`): crash 3 of 3 outside a debugger; exit 0 under gdb and with `ld --disable-high-entropy-va`; crash with `--disable-dynamicbase`. So it depends on the image address, not on ASLR as such.
  Calling `run` at 8 stack depths with our linker gives the right result at `-O0` and `-O1`, so stack alignment is not shown to matter.
- Files: `_workspaces/artifacts/fullrun-16/gnuld.err`; `p.obj`, `gnu.exe`, `gnu_low.exe`, `gnu_nodyn.exe`, `gnu.map`, `self.exe` in the session scratchpad `gnuld2`.
- `gnu_ld_run.test` takes about 7 minutes; while working, run single programs.

## Log
- 2026-12-25 created by orchestrator (new failure of sweep 16)
- 2026-12-25 01:17:35 started (attempt 1) T799m-impl
- 2026-12-25 09:26:43 accepted by QA -> done
