---
id: T528f
title: E13.6 — A failing build names the item, its address and what to write; 64-bit integers in JSON diagnostics; unwritable output
phase: P13-low-level-systems-unsafe-frees
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T528a, T528e, T558a]
priority: 10
status: done
attempts: 1
paths: [compiler/diag/json.ax, compiler/link/linker.ax, compiler/driver/pipeline.ax, compiler/driver/stages/build.ax, compiler/types/check/items.ax, tests/link/at_diagnostics, tests/driver/output_unwritable, tests/ui/fixed_addr_diag]
spec: [spec/SPEC-55-fixed-address-declarations.md, spec/decisions/ADR-0065-fixed-address-image-emission.md, spec/diagnostics.md]
covers: [REQ-OWNER-014]
started: 2026-12-27 10:02:08
finished: 2026-12-27 11:22:04
---
# T528f — E13.6 — A failing build names the item, its address and what to write

## Goal
REQ-OWNER-014: a diagnostic says exactly what to write instead. Three gaps, measured 2026-12-23:
- `AX_LINK_AT_UNPLACEABLE` prints one long sentence for all containers and names neither the item nor the address.
- `write_data` in `compiler/diag/json.ax` prints integers with `val as u32`: `data.image_base` 0x1_4000_0000 is printed as 1073741824, and every other value of 4 GiB or more is wrong too
  (also `size_of_image` of `AX_LINK_IMAGE_TOO_LARGE`).
- `build -o nodir/x.exe` (also `.obj`, `.lib`, `.dll`) ends with rc=1 and no output at all. `AX_IO_WRITE_FAILED` exists in `spec/diagnostics.md` for this case, but nothing reports it.

## Scope
- JSON integers are printed in full as signed 64-bit decimals, `i64` minimum included.
- Addresses in `data` (`address`, `image_base`) are strings such as `"0xffff8000fee00000"` (ADR-0065 D10), from the linker and from `AX_UNSAFE_MISALIGNED_AT` in `compiler/types/check/items.ax`.
- `AX_LINK_AT_UNPLACEABLE`: the text names the item as written in the source (not `.at.text.x` or `__ax_static_28_X`), its address, the one reason that applies, and the remedy for that reason:
  below the first possible address of the PE image (give that address), past the size limit (give the last address), in a DLL (an address in a DLL cannot be fixed: use an executable),
  4 GiB or more in an `.obj` / `.lib` (build the executable directly from the sources). `--format bin` is named only where it helps.
- Every failed write of an output file in `pipeline.ax` (executable, `.obj`, `.lib`, `.dll`, import library, raw image, dep file) is `AX_IO_WRITE_FAILED` with `data.path`.
- `driver_execute_build_into_ctx` never returns `AX_EXIT_DIAG` without a diagnostic: when it would, it reports `AX_ICE_INTERNAL`.

## Acceptance
- [ ] `tests/link/at_diagnostics`: for each reason above, exact text and exact JSON; following the remedy in the text gives a build that succeeds (the test does it).
- [ ] JSON values 0x7FFFFFFF, 0x80000000, 0x1_0000_0000 and a negative value are exact.
- [ ] `tests/driver/output_unwritable`: a missing directory for each artifact kind gives `AX_IO_WRITE_FAILED` with the path, rc=1.
- [ ] The new tests fail on a compiler without the change (state it in the report).
- [ ] `FIXED-POINT (O1) OK`; task gate passes in `build-snap-T528f`, failing ids within `_workspaces/baseline-failures.txt`.
- [ ] Report `_workspaces/reports/T528f-report.md` with exact `## Files changed`.

## Out of scope
- `AX_LINK_AT_OVERLAP` (T528d); source spans for linker diagnostics; `bootstrap/axiom0/` (frozen), `docs/`.

## Log
- 2026-12-23 created by architect (unblock-T528a, T528a-qa round 2)
- 2026-12-26 orchestrator: priority -> 12 (owner request: close near-complete P13 phase early)
- 2026-12-27 10:02:08 started (attempt 1) T528f-impl
- 2026-12-27 11:22:04 accepted by QA -> done
