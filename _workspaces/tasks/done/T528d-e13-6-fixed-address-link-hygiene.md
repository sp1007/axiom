---
id: T528d
title: E13.6 — Fixed-address linking: no writable+executable merge, structured overlap diagnostics, COFF relocation offsets of pinned sections
phase: P13-low-level-systems-unsafe-frees
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T528a, T528e, T528f]
priority: 10
status: done
attempts: 1
paths: [compiler/link, compiler/obj, compiler/driver/opts.ax, compiler/driver/pipeline.ax, compiler/driver/stages/build.ax, tests/link/fixed_addr, tests/link/fixed_addr_image]
spec: [spec/SPEC-55-fixed-address-declarations.md, spec/decisions/ADR-0065-fixed-address-image-emission.md, spec/diagnostics.md]
covers: [REQ-OWNER-003]
started: 2026-12-27 11:22:30
finished: 2026-12-27 13:08:11
---
# T528d — E13.6 — Fixed-address linking: no writable+executable merge, structured overlap diagnostics, COFF relocation offsets of pinned sections

## Goal
Close the notes of `_workspaces/reports/T528a-qa.md` that were not failures of T528a.

## Scope
- ADR-0065 D6: a PE page group whose pins would make one section both writable and executable fails with `AX_LINK_AT_UNPLACEABLE`; the help says to put them on
  different pages or to use `--format bin`.
- `AX_LINK_AT_OVERLAP` from the linker carries `data.symbol_a`, `data.symbol_b`, `data.address` (AXS-ADR-023) and prints its code once.
- `.obj` files: the relocation `VirtualAddress` of a pinned section is the offset in the section plus the section's `VirtualAddress`, as PE/COFF requires. The writer, the
  reader and the streaming reader change together; unpinned sections (`VirtualAddress` 0) stay byte-identical.
- `--format` is in the usage text.

## Acceptance
- [ ] A pinned `fn` and a pinned `static mut` on one page: diagnostic in PE, correct bytes with `--format bin`; on two pages the PE links and `objdump -h` shows no section with both CODE and
      write permission.
- [ ] `check --json`-style output of a linker overlap has the three data fields; the text output has the code once.
- [ ] `objdump -dr` of an `--emit obj` file with a pinned `fn` that calls another function shows the relocation inside the call instruction; linking that `.obj` back gives the same image
      as a direct build.
- [ ] The new tests fail on a compiler without the change (state it in the report).
- [ ] `FIXED-POINT (O1) OK`; task gate passes in `build-snap-T528d`, failing ids within `_workspaces/baseline-failures.txt`, `0 WEAK-NATIVE` for the new tests.
- [ ] Report `_workspaces/reports/T528d-report.md` with exact `## Files changed`.

## Out of scope
- `bootstrap/axiom0/` (frozen), `docs/`.

## Log
- 2026-12-23 created by architect (T528a-qa notes)
- 2026-12-23 architect (unblock-T528a): runs after T528e and T528f, which edit the same linker file; the text and data of `AX_LINK_AT_UNPLACEABLE` are T528f
- 2026-12-26 orchestrator: priority -> 13 (owner request: close near-complete P13 phase early)
- 2026-12-27 11:22:30 started (attempt 1) T528d-impl
- 2026-12-27 13:08:11 accepted by QA -> done
