---
id: T528e
title: E13.6 — PE images without pins obey the loader limits (95 or more sections, SizeOfImage above 0x77000000)
phase: P13-low-level-systems-unsafe-frees
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T528a]
priority: 13
status: done
attempts: 1
paths: [compiler/link/linker.ax, compiler/link/pe.ax, tests/link/pe_loader_limits, tests/link/reloc_range]
spec: [spec/decisions/ADR-0065-fixed-address-image-emission.md, spec/SPEC-27-separate-compilation-linker-v2.md, spec/diagnostics.md]
covers: []
started: 2026-12-26 10:55:31
finished: 2026-12-26 11:28:37
---
# T528e — E13.6 — PE images without pins obey the loader limits

## Goal
Every PE image that the linker writes with rc=0 can be loaded by Windows (ADR-0065 D9). Today, at HEAD `0cfe3f40` and with T528a, two kinds of image without pins link without a
diagnostic and do not load (ERROR_BAD_EXE_FORMAT, 193; T528a-qa round 2):
- 95 or more sections: SizeOfHeaders is 0x1200 or more, but `linker_assign_rvas` always gives the first section RVA 0x1000;
- SizeOfImage above 0x77000000 (an extra object with 0x77000000 bytes of `.bss`): `LNK_IMAGE_SIZE_LIMIT` is 0x80000000.

## Scope
- `linker_assign_rvas`, branch without pins: the first RVA is `SizeOfHeaders` of the final section count rounded up to `sec_align` (T528a already has this as the helper next to
  `lnk_pinned_headers_size`). Reuse it; do not add a second formula. An image with 94 sections or fewer stays byte-identical.
- No section may be added after the RVAs are assigned. Check it for every caller: single object model, multi-input link, both DLL writers, streaming and buffer path.
- One size limit: `LNK_IMAGE_SIZE_LIMIT` becomes 0x77000000 and replaces `LNK_PE_LOADER_IMAGE_LIMIT`. The text and `data.limit` of `AX_LINK_IMAGE_TOO_LARGE` show the new value.
- More than 65535 sections is `AX_LINK_IMAGE_TOO_LARGE`, never a cut 16-bit field.
- `lnk_loader_accepts` runs on the finished header of every PE image (EXE and DLL, with and without pins) before the first byte is written. A violation there is a linker defect:
  report `AX_ICE_INTERNAL` and write nothing. The reports for pins stay as T528a defines them.
- Look for code that assumes the first section is at 0x1000.

## Acceptance
- [ ] `tests/link/pe_loader_limits`: freestanding EXE and DLL, hosted EXE, with 93 to 97 and 195 to 198 sections (`@section` items) load and return the expected value; the same through an extra `.obj`,
      `-O1` and `--hardened`.
- [ ] `.bss` in an extra object so that SizeOfImage is exactly 0x77000000 loads; one page more gives `AX_LINK_IMAGE_TOO_LARGE`, rc=1 and no output file.
- [ ] Images with 94 sections or fewer are byte-identical to those of the HEAD compiler (at least 50 programs of `tests/run`, the freestanding tests, one DLL; the report names them).
- [ ] The new tests fail on a compiler without the change (state it in the report); tests that pinned the limit 2147483648 are adapted.
- [ ] `tests/link/fixed_addr_image` stays green; `FIXED-POINT (O1) OK`; task gate passes in `build-snap-T528e`, failing ids within `_workspaces/baseline-failures.txt`.
- [ ] Report `_workspaces/reports/T528e-report.md` with exact `## Files changed`.

## Out of scope
- Merging sections to reduce their number; ELF; `bootstrap/axiom0/` (frozen), `docs/`.

## Notes
- Search `tests` for `2147483648` and `0x80000000`. If a test outside `paths:` pins the old limit, report the path gap instead of leaving it red.

## Log
- 2026-12-23 created by architect (unblock-T528a, T528a-qa round 2)
- 2026-12-26 10:55:31 started (attempt 1) T528e-impl
- 2026-12-26 11:28:37 accepted by QA -> done
