---
id: T785
title: E18.8 — Linker: range-checked relocation patching, `AX_LINK_RELOC_OUT_OF_RANGE` / `AX_LINK_IMAGE_TOO_LARGE`, stack-reserve pin
phase: P18-compiler-architecture-2-0
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: []
priority: 40
status: done
attempts: 1
paths: [compiler/link/linker.ax, compiler/link/pe.ax, tests/link/reloc_range, tools/gen_coff_obj.py, tests/selfhost/link/qa_pe_headers_and_imports.ax.in]
locks: [compiler/diag/format.ax, tools/affected_map.txt]
spec: [spec/decisions/ADR-0064-compiler-memory-budget-streaming-pipeline.md, spec/SPEC-27-separate-compilation-linker-v2.md, spec/decisions/ADR-0003-backend-pipeline-robustness.md, spec/diagnostics.md]
covers: [REQ-LNK-155]
started: 2026-12-19 19:08:16
finished: 2026-12-19 22:13:42
---
# T785 — E18.8 — Linker: range-checked relocation patching, `AX_LINK_RELOC_OUT_OF_RANGE` / `AX_LINK_IMAGE_TOO_LARGE`, stack-reserve pin

## Goal
ADR-0064 D7/D8. `compiler/link/linker.ax` writes `REL32`, `REL32_1..5`, `ADDR32NB`, `ADDR32` and `SECREL` with an
`as i32` truncation in both relocation loops (about lines 1182-1196 and 5359), so an image whose code and data are more
than 2 GiB apart is silently corrupted; SPEC-27 §relocations requires `AX_LINK_RELOC_OUT_OF_RANGE` /
`AX_LINK_IMAGE_TOO_LARGE`, which exist in `compiler/diag/code.ax` but are never emitted.

## Scope
- One checked patch helper used by both relocation loops: `REL32`/`REL32_k` signed 32-bit after the displacement
  formula; `ADDR32NB`, `SECREL` unsigned 32-bit; `ADDR32` unsigned 32-bit final VA. Overflow -> `AX_LINK_RELOC_OUT_OF_RANGE`
  (data: symbol, section, offset, type, value), no output file. `SizeOfImage` > 2 GiB (SPEC-27) -> `AX_LINK_IMAGE_TOO_LARGE`
  before any section is patched.
- `tools/gen_coff_obj.py`: small generator of COFF x64 objects for tests (a `.text` with a call/`lea` REL32 to a symbol
  in a huge `.bss`, an `ADDR32NB` record, sizes as arguments) — uses uninitialised sections so no large file is written.
- `tests/link/reloc_range`: (1) target 2.5 GiB away -> exact diagnostic; (2) target 2 GiB - 4 KiB away -> links and runs
  (prints a checksum of a byte read through the relocation); (3) `.bss` totalling 3 GiB -> `AX_LINK_IMAGE_TOO_LARGE`;
  (4) PE header pin: default `SizeOfStackReserve` = 0x100000 and commit 0x1000 (ADR-0064 D8, ADR-0003), and
  `--stack-reserve 8388608` sets 0x800000; (5) existing link tests unchanged.
- If a message table entry is missing in `compiler/diag/format.ax`, add it (locked file: move it to `paths:` before
  `start`, locks are not snapshotted).

## Acceptance
- [ ] All four cases above pass with exact expected diagnostics/stdout; no relocation write without a range check
  (report lists every `pe_write_i32_le` call in `compiler/link/` and its check).
- [ ] Mutation proof: removing the check makes case (1) FAIL by output, not by crash only.
- [ ] Self-host fixed point holds (`build_axiomc.py --stage 3 --opt both`), outputs byte-identical for the run corpus.
- [ ] Full task gate passes in the snapshot; `_workspaces/reports/T785-report.md` with exact `## Files changed`.

## Out of scope
- Editing `docs/` or `bootstrap/axiom0/` (frozen at `axiom0-frozen`).
- Generated selfhost bundles (harness-owned; never list them).

## Notes
Epic E18.8 (ADR-0064). Measure heavy compiles one at a time (`-j 1`) and state machine load in the report.

## Log
- 2026-12-17 created by architect (ADR-0064, owner request: compiler memory)
- 2026-12-19 19:08:16 started (attempt 1) T785-impl
- 2026-12-19 22:13:42 accepted by QA -> done
