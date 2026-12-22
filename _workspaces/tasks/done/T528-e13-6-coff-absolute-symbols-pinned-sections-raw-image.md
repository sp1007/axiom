---
id: T528
title: E13.6 — COFF/PE absolute symbols, pinned VMA sections & freestanding raw-binary image writer for @at / @addr
phase: P13-low-level-systems-unsafe-frees
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T504, T513, T526]
priority: 177
status: done
attempts: 1
paths: [compiler/lir, compiler/target/x64, compiler/obj, compiler/link, tests/link/fixed_addr, tests/run/fixed_addr_oracle]
spec: [spec/SPEC-55-fixed-address-declarations.md, spec/decisions/ADR-0001-fixed-address-declarations.md, 0071, 0097, tasks/0328]
covers: [REQ-OWNER-008, REQ-OWNER-003, REQ-OWNER-011]
started: 2026-12-22 04:19:04
unblocks: 1
finished: 2026-12-22 09:13:35
---
# T528 — E13.6 — COFF/PE absolute symbols, pinned VMA sections & freestanding raw-binary image writer for @at / @addr

## Goal
Provide the object-model and linker support for `@at`/`@addr` (absolute symbols, pinned VMA sections, overlap detection, flat raw-image writer) and make constant and dynamic fixed-address items work natively in `--profile hosted` (`ADR-0001 §4`, `REQ-OWNER-003`, `REQ-OWNER-008`). The end-to-end freestanding path (backend emission, `--format bin` CLI, PE placement) is T528a (`ADR-0065`).

## Scope
- `compiler/obj`: `IMAGE_SYM_ABSOLUTE` (`SectionNumber = -1`) symbols and sections with an explicit pinned VMA.
- `compiler/link`: pinned section VMAs, `AX_LINK_AT_OVERLAP` between pinned sections, relocations against absolute symbols, flat raw-binary image writer (library API).
- `compiler/lir`: hosted native lowering of constant and dynamic fixed-address statics and functions, including item-scope initialisers.
- Catch-up (ADR-0005): remove `// native-after: T528` from the four tests in `tests/run/fixed_addr_oracle`. Change nothing else in those files.

## Acceptance
- [ ] `tests/link/fixed_addr` verifies, through the real `compiler/obj` + `compiler/link` and `objdump`, absolute symbols, pinned VMAs, cross-object overlap rejection and raw image bytes; and natively `fn_addr(isr) == 0x2000_0000usize` / `static_addr` / `address_of` round trips.
- [ ] `grep -rn "native-after: T528" tests` prints nothing; all four `tests/run/fixed_addr_oracle` tests pass on interp, native and native-O1 with 0 WEAK-NATIVE.
- [ ] The regression scope named in the report is run to completion on the final build (its `TOTAL` line is quoted), and the task gate passes in the snapshot (`axiomc2.exe`).
- [ ] Report `_workspaces/reports/T528-report.md` with exact `## Files changed`, ending `STATUS: COMPLETE`.

## Out of scope
- Emission from freestanding `@at` source, `--format bin` CLI, PE placement and sized absolute-symbol overlap (T528a, ADR-0065). Unrelated epics; editing `docs/` or `bootstrap/axiom0/` (frozen at `axiom0-frozen`).

## Notes
- Phase P13 (`P13-low-level-systems-unsafe-frees`). `bootstrap/axiom0` is frozen at tag `axiom0-frozen` (ROADMAP R3); all compiler and library changes live in `compiler/` and `std/`.
- Build and test inside the task snapshot (`python tools/build_axiomc.py --out build-snap-T528/build` and `python tools/axtest.py --compiler build-snap-T528/build/axiomc2.exe --exclude-requires axiom0-internal`).
- All Axiom source code and examples use canonical syntax (`axiom-syntax`).

- Round after the 2026-12-22 unblock is a short finishing round. The implementation in the working tree is kept; edit it only if a test fails. Take a fresh `taskctl.py snapshot T528` (HEAD has moved), delete the four marker lines, build once, run `tests/link/fixed_addr`, `tests/run/fixed_addr_oracle` and the regression scope of the report. `_workspaces/T528_suite2.log` (final build) stops at its header, so that result does not exist yet; the report's "see Round notes below" points to nothing. Remove the blocker section and correct "complete" claims about `--format bin` to refer to T528a.

## Log
- 2026-11-03 02:05:00 created by T213 (P13 phase planning)
- 2026-12-08 17:02:21 covers += REQ-OWNER-011 (metadata only)
- 2026-12-21 17:51:12 started (attempt 1) T528-impl
- 2026-12-21 21:17:38 requeue: restart (not charged: attempt refunded)
- 2026-12-22 00:32:47 started (attempt 1) T528-impl
- 2026-12-22 04:09:49 block: paths: tests/run/fixed_addr_oracle/{dynamic_base_offset,uart_mmio_poll,vector_table_and_rom,volatile_uart_ops}.ax must lose the line '// native-after: T528' (outside T528 paths); implementation and tests reported complete in T528-report.md; impl agent stopped as overdue (217/180 min) while waiting on a build
- 2026-12-22 architect (unblock-T528): paths += tests/run/fixed_addr_oracle; scope rewritten to the delivered library + hosted layer; end-to-end freestanding emission and `--format bin` moved to T528a (ADR-0065)
- 2026-12-22 04:17:00 unblocked (cycle 1) 
- 2026-12-22 04:19:04 started (attempt 1) T528-impl2
- 2026-12-22 09:13:35 accepted by QA -> done
