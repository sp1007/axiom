---
id: T528a
title: E13.6 — Emit @at / @addr items as absolute symbols and pinned sections in freestanding images; --format bin; PE placement
phase: P13-low-level-systems-unsafe-frees
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T528, T558]
priority: 177
status: doing
attempts: 1
paths: [compiler/obj, compiler/link, compiler/lir/builder.ax, tests/link/fixed_addr, tests/link/fixed_addr_image, compiler/backend/session.ax, compiler/driver/pipeline.ax, compiler/driver/opts.ax, compiler/driver/mod.ax, compiler/diag/code.ax]
spec: [spec/SPEC-55-fixed-address-declarations.md, spec/decisions/ADR-0065-fixed-address-image-emission.md, spec/decisions/ADR-0001-fixed-address-declarations.md, spec/decisions/ADR-0057-boot-kernel-capability-primitives.md]
covers: [REQ-OWNER-003, REQ-OWNER-008, REQ-OWNER-011]
started: 2026-12-22 21:30:14
agent: T528a-impl
---
# T528a — E13.6 — freestanding emission of fixed-address items and `--format bin`

## Goal
A freestanding or kernel program with `@at`/`@addr` items compiled by the `axiomc` command line has every item at its
declared address in the final image (SPEC-55 AXS-ADR-022/023, ADR-0065). T528 delivered the object/linker library; no
production code calls it yet.

## Scope
- Backend emission in unhosted profiles (`fixed_unhosted`), for constant addresses:
  - placed `fn` with a body → pinned section `.at.text.<name>`; placed `static` with an initialiser → `.at.rdata.<name>`
    or, for `static mut`, `.at.data.<name>`, including vector tables with relocations to placed functions;
  - overlays → absolute symbols with their declared size, and no section bytes.
  The item is no longer also emitted in `.text` / `.data`. Every emission path (normal, cached, `--low-memory`) agrees.
- `--format bin` for `--profile freestanding` and `--profile kernel`, using T528's raw image writer. It is rejected with a
  driver diagnostic in other profiles and with `--emit` kinds that are not images. Non-loadable sections (`.drectve`,
  `.axmeta`) are not in the image.
- PE images: ADR-0065 D2 placement or `AX_LINK_AT_UNPLACEABLE`; COFF 32-bit limit: ADR-0065 D3; sized absolute symbols in
  the overlap check: ADR-0065 D4.

## Acceptance
- [ ] `tests/link/fixed_addr_image`: from `.ax` source through the CLI, `--emit obj` shows (`objdump -h -t`) the pinned
      sections at their VMAs and the overlay as an absolute symbol, and the placed items are absent from `.text`/`.data`.
- [ ] The same directory: a `--format bin` image with a vector table, a placed `fn` and an initialised `static` has the
      expected bytes at `A - A_min` (vector entries equal the declared function addresses) and zero-filled gaps.
- [ ] Negative tests: a PE pin below ImageBase and a COFF address of 4 GiB or more give `AX_LINK_AT_UNPLACEABLE`; an overlay
      overlapping a placement gives an overlap diagnostic; `--format bin` in `--profile hosted` is rejected.
- [ ] A PE image with a representable pin has the section at RVA `A - ImageBase` (checked with `objdump -h`).
- [ ] Hosted fixed-address tests (`tests/run/fixed_addr_oracle`, `tests/run/unsafe/addr_native`) stay green; task gate passes
      in the snapshot (`axiomc2.exe`).
- [ ] Report `_workspaces/reports/T528a-report.md` with exact `## Files changed`.

## Out of scope
- `--image-base`, `--code-model kernel` (T699g); 16/32-bit relocations and the boot-image layout rules (T699a, T699d); ELF.
  Editing `docs/` or `bootstrap/axiom0/`.

## Notes
- Reproduction (2026-12-22): `axiomc build --profile freestanding --emit obj` of `@at(0x2000_0000) unsafe fn` plus
  `@at(0x4000_2000) unsafe static mut X: u32 = 55u32` puts both in ordinary sections, while the code loads from the literal
  address, so the initialiser is lost.
- Build and test in `build-snap-T528a`. Canonical syntax only (`axiom-syntax`).

## Log
- 2026-12-22 created by architect (unblock-T528, ADR-0065): split from T528
- 2026-12-22 architect (unblock-T558 cycle 2, ADR-0066): depends += T558, whose uncommitted edits are in files this task also owns or locks
- 2026-12-22 21:30:14 started (attempt 1) T528a-impl
