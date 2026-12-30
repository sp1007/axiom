---
id: T652
title: E16.9 — Linux x86-64 conformance suite (static ELF, C boundary, host independence)
phase: P16-targets-platforms
owner: axiom-qa
reviewer: axiom-architect
model: sonnet
gate_model: sonnet
depends: [T066, T066e, T651i, T651k]
priority: 95
status: done
attempts: 1
paths: [tests/conformance/p16/e16_9_linux_x64_static]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md, spec/decisions/ADR-0068-linux-host-first.md]
covers: [REQ-TGT-102, REQ-TGT-105, REQ-TGT-106, REQ-TGT-111, REQ-TGT-112, REQ-OWNER-010, REQ-OWNER-015]
started: 2026-12-30 15:09:27
finished: 2026-12-30 16:03:32
---
# T652 — E16.9 — Linux x86-64 conformance suite (static ELF, C boundary, host independence)

## Goal
Certify epic E16.9 against SPEC-80 as amended by ADR-0068.

## Scope
- C boundary: SysV cases of T066 as a systematic matrix (1 to 10 integer and float arguments, struct classes, return classes, callbacks, preserved registers, stack alignment).
- ELF structure: headers, segments, permissions, symbols, `SHN_ABS`, determinism.
- `--interp` against native Linux: UTF-8 output, arguments, environment, files, heap, threads, panic code 101.
- Host independence (`AXS-ELFS-061`): the same program built on both hosts gives the same bytes.
- Rejections of `AXS-ELFS-058` that remain.
- Speed of the shared register convention (ADR-0068 "Revisit"): time the P15 benchmarks on Linux and Windows on the same machine and record the numbers; no limit.

## Acceptance
- [ ] All tests in `tests/conformance/p16/e16_9_linux_x64_static` pass with `0 WEAK-NATIVE`; `reqcov.py --strict` and `harness_check.py` exit 0.
- [ ] Each rule `AXS-ELFS-001..062` is listed in the suite README with its test, or with the task that delivers it.
- [ ] Task gate passes; build warning-free; archcheck clean; report `_workspaces/reports/T652-report.md` with exact `## Files changed`.

## Out of scope
- Dynamic ELF (T660).
- Editing `docs/` or `bootstrap/axiom0/`.

## Notes
- Run Linux programs from Windows with `wsl.exe -d <distro> --exec <path>`, never `wsl.exe -- bash -c` (it expands `$` twice). Do not install packages in WSL: it has binutils and python3, but no gcc and no `python` command.

## Log
- 2026-11-03 08:35:00 created by T216 (P16 phase planning)
- 2026-12-08 17:02:16 covers += REQ-OWNER-010 (metadata only)
- 2026-12-23 rescoped (T313 removed; depends on the split tasks; host independence added) by architect (plan-linux-host-1223, ADR-0068)
- 2026-12-30 15:09:27 started (attempt 1) T652-impl
- 2026-12-30 16:03:32 accepted by QA -> done
