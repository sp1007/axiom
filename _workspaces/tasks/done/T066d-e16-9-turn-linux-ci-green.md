---
id: T066d
title: E16.9 — Turn `linux-x86_64` public CI job green: update `tests/windows-only.list` and fix Linux test scripts/failures
phase: P16-targets-platforms
owner: axiom-qa
reviewer: axiom-architect
model: sonnet
gate_model: sonnet
depends: [T066a, T651j]
priority: 10
status: done
attempts: 1
paths: [tests/windows-only.list, tests/conformance/p12/e12_1_integers, tests/run/derive_bodies/check_derive_rebuild.py, tests/run/fmt_cli/fmt_cli_oracle.py, tests/driver/output_unwritable, tests/ui/instance_move_check, tests/modules/std_fs_import, tests/run/mem_report, tests/opt/optir_verify_bounds]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md, spec/decisions/ADR-0068-linux-host-first.md]
covers: [REQ-OWNER-015]
started: 2026-12-27 13:15:25
finished: 2026-12-27 17:38:12
---
# T066d — Turn `linux-x86_64` public CI job green

## Goal
Since `T066a` enabled the `linux-x86_64` GitHub Actions job, `Windows x64` is green (0 FAIL) while `Linux x86-64` fails
~53 of 9,036 tests (CI run `52060393554`), which also causes `compare-linux-hash` to be skipped on every push.

Bring `linux-x86_64` (`tools/ci_hosted.py --list-file tests/ci-hosted-linux.list` in WSL) to **0 FAIL** cleanly:
- Never weaken or remove a test that should pass on Linux.
- Genuine Windows-only tests added after `T651i` (`--panic unwind`, `@link`, PE/COFF `fixed_addr`/`pe_loader_limits`/`at_diagnostics`)
  belong in `tests/windows-only.list` with clear reasons.
- Test scripts that hardcode `.exe` or Windows-specific paths (`conformance/p12/e12_1_integers/std_*.test`,
  `run/derive_bodies/check_derive_rebuild.py`, `run/fmt_cli/fmt_cli_oracle.py`, `driver/output_unwritable`,
  `ui/instance_move_check`, `opt/optir_verify_bounds`) must work portably on both Windows and Linux.
- Real compiler/std bugs on Linux (e.g. `run/panic_message/*` missing `__ax_unwind_report`, `run/mem_report/process_memory.ax`
  exit 3, `modules/std_fs_import/qa_fs_readdir_sort.ax` byte 57, `ui/linux_target/linux_target.test` on Linux host):
  diagnose each root cause cleanly in the report. If a failure is a real Linux compiler/std bug outside this task's `paths:`,
  either fix the test script if it's a test bug, or temporarily add a clearly-commented `TODO(T066e)` entry in
  `tests/windows-only.list` AND list the exact follow-up bug details in `_workspaces/reports/T066d-report.md` so the
  orchestrator can file a dedicated compiler/std fix task immediately.

## Acceptance
- [ ] In WSL (`build-snap-T066d/`), `python3 tools/ci_hosted.py --list-file tests/ci-hosted-linux.list --compiler <linux axiomc> --out-dir <tmp>`
      exits **0** (`FAIL 0`), and `python3 tools/ci_hosted.py --check --list-file tests/ci-hosted-linux.list` exits **0**.
- [ ] On Windows, `python tools/ci_hosted.py --check --list-file tests/ci-hosted.list` exits **0** and all modified test
      scripts still pass on Windows (`0 FAIL`).
- [ ] Every added line in `tests/windows-only.list` has a concrete reason (Windows-only feature or filed `TODO` Linux bug).
- [ ] `tools/archcheck.py` clean; `taskctl.py changes T066d` clean; report `_workspaces/reports/T066d-report.md` with exact
      `## Files changed` and root-cause table for all ~53 Linux CI failures.

## Out of scope
- Editing `compiler/` or `std/` (file follow-up bugs in report instead), `docs/`, `bootstrap/axiom0/`.

## Log
- 2026-12-27 created by orchestrator from Linux CI run 52060393554 (56 failures -> 53 after async_valid_moves.ax fix)
- 2026-12-27 13:15:25 started (attempt 1) T066d-impl
- 2026-12-27 17:38:12 accepted by QA -> done
