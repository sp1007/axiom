---
id: T066
title: E16.9 — SysV AMD64 calls at the `extern "C"` boundary; `.o`/`.a` output and input on Linux
phase: P16-targets-platforms
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T216, T650, T066b, T066c, T651b]
priority: 93
status: blocked
attempts: 1
paths: [compiler/abi/sysv64.ax, compiler/abi/win64.ax, compiler/abi/mod.ax, compiler/target/x64/isel.ax, compiler/target/x64/frame.ax, compiler/backend/session.ax, compiler/lir/builder.ax, compiler/elf/object.ax, compiler/driver/target_linux.ax, compiler/driver/pipeline.ax, compiler/driver/stages/objemit.ax, compiler/driver/stages/build.ax, compiler/driver/stages/inspect.ax, tests/run/linux_c_abi, tests/ui/linux_c_abi, tests/ui/linux_target, tests/selfhost/abi/gen_abi_tests.py, tests/selfhost/backend/gen_backend_tests.py, tests/selfhost/driver/gen_driver_tests.py, tests/selfhost/isel/gen_isel_tests.py, compiler/elf/start.ax, tools/affected_map.txt]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md, spec/decisions/ADR-0068-linux-host-first.md, 0192, 0053]
covers: [REQ-TGT-041, REQ-TGT-042, REQ-TGT-043, REQ-TGT-101]
timeout_min: 300
started: 2026-12-28 07:48:21
---
# T066 — E16.9 — SysV AMD64 calls at the `extern "C"` boundary; `.o`/`.a` output and input on Linux

## Goal
Axiom programs for Linux can call C code and be called by it, and can write and link `.o` and `.a` files.

## Scope
- `CallConv.SysV64` classification and lowering (`AXS-ELFS-010..019`) for `extern "C"` / `extern "system"` definitions, calls and calls through function pointers on `x86_64-linux`. Plain `fn` keeps the Axiom convention (`AXS-ELFS-020`, ADR-0068 D2).
- A call from Axiom code to a SysV function treats `rdi`, `rsi`, `xmm6..xmm15` as clobbered; a SysV definition preserves at least `rbx`, `rbp`, `r12..r15`.
- `--emit=obj`, `--kind obj`, `--kind lib` write ELF `.o` / GNU `.a`; `.o`, `.a`, `-L`, `-l` inputs are accepted. Remove these entries from the rejection list of `AXS-ELFS-058`. `@link` of a shared library stays rejected (T659).

## Acceptance
- [ ] Both directions against objects compiled by `clang --target=x86_64-linux-gnu -c` (or checked-in fixtures made by it, with the C source): 1 to 10 integer and float arguments, mixed structs of 1 to 24 bytes, struct returns in each class, hidden return pointer, variadic call with `AL`, callback from C into Axiom that keeps callee-saved registers, a caller whose live values sit in `rdi`/`rsi`/`xmm6+` across the call.
- [ ] Every case runs at `-O0` and `-O1` in WSL with exact expected values.
- [ ] Windows output is byte-identical to the output before this task (fixed point and an object comparison).
- [ ] Task gate passes; build warning-free; archcheck clean; report `_workspaces/reports/T066-report.md` with exact `## Files changed`.

## Out of scope
- Changing the Axiom convention. Shared libraries, PIE, libc (`T658`, `T659`).
- Editing `docs/` or `bootstrap/axiom0/`.

## Notes
- Errors here are silent at run time: compare with the C compiler, not with a second Axiom program only.
- Under `--profile kernel` no code may use memory below `rsp` (SPEC-92, ADR-0057 D8).
- Run Linux programs from Windows with `wsl.exe -d <distro> --exec <path>`, never `wsl.exe -- bash -c` (it expands `$` twice). Do not install packages in WSL: it has binutils and python3, but no gcc and no `python` command.

## Log
- 2026-11-03 08:35:00 refined by T216 (added T313, T650 depends, narrow paths, covers)
- 2026-12-08 17:02:22 architect (plan-bootloader, ADR-0057 D8): under --profile kernel the SysV lowering must never use memory below rsp (no red zone) - SPEC-92 rule
- 2026-12-23 rescoped (SysV only at the C boundary; T313 removed; image writer moved to T066b, object files to T066c) by architect (plan-linux-host-1223, ADR-0068)
- 2026-12-28 07:48:21 started (attempt 1) T066-impl
- 2026-12-28 orchestrator: QA round 1 FAIL; paths += compiler/elf/start.ax (its stubs are called with SysV registers now) and tools/affected_map.txt (the task gate does not select the Linux tests for ABI/backend changes)
- 2026-12-28 17:40:50 block: QA round 2 FAIL: (1) @repr(packed) struct with aligned fields classified MEMORY, C uses registers (compiler/abi/sysv64.ax); (2) foreign ELF .bss sized from symbols instead of sh_size, section alignment >= 128 lost (needs compiler/obj/coff.ax, outside paths); (3) C constructors never run, ifunc calls hit the resolver: refuse with an error. Test run/linux_c_abi/qa_foreign_objects. See T066-qa.md round 2
