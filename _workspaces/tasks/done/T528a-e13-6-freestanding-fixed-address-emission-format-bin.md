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
status: done
attempts: 1
paths: [compiler/obj, compiler/link, compiler/lir/builder.ax, tests/link/fixed_addr, tests/link/fixed_addr_image, compiler/backend/session.ax, compiler/driver/pipeline.ax, compiler/driver/opts.ax, compiler/driver/mod.ax, compiler/diag/code.ax]
spec: [spec/SPEC-55-fixed-address-declarations.md, spec/decisions/ADR-0065-fixed-address-image-emission.md, spec/decisions/ADR-0001-fixed-address-declarations.md, spec/decisions/ADR-0057-boot-kernel-capability-primitives.md]
covers: [REQ-OWNER-003, REQ-OWNER-008, REQ-OWNER-011]
started: 2026-12-23 10:31:18
unblocks: 1
finished: 2026-12-23 19:05:28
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
- [ ] `tests/link/fixed_addr_image/qa_image_high_addr_containers.test` passes unchanged.
- [ ] Added to `fixed_addr_image_oracle.py`, each with `--profile freestanding` and `kernel`: an overlay at `0xFFFF_8000_FEE0_0000` builds as `--kind lib` (one and two user modules),
      `--kind obj`, `--emit obj` and `--kind dll`; `objdump -t` of the object has no symbol for it, while an overlay at `0xFFFF_FFFC` still has its absolute symbol; a DLL that links
      such a library, with the overlay at `0x7_0000_0000`, reads the mapped value (load it as `LOAD_DLL` in `qa_image_adversarial_oracle.py` does). A placed `fn` and a placed `static` at 4 GiB or more give `AX_LINK_AT_UNPLACEABLE` and no output file for the same four kinds.
- [ ] `coff_write_path_bytes` with a pinned section at 4 GiB returns false and creates no file (extend `tests/link/fixed_addr/qa_pinned_vma_zero_oracle.py`, mode `4gib`).
- [ ] `grep coff_write_to_buf compiler/driver` finds the import and one call.
- [ ] A PE image with a representable pin has the section at RVA `A - ImageBase` (checked with `objdump -h`).
- [ ] Hosted fixed-address tests (`tests/run/fixed_addr_oracle`, `tests/run/unsafe/addr_native`) stay green; task gate passes
      in the snapshot (`axiomc2.exe`).
- [ ] Report `_workspaces/reports/T528a-report.md` with exact `## Files changed`.

## Remaining work (unblock 2026-12-23, ADR-0065 D7, D8): one short round
Everything else is written, uncommitted, in the main tree and gated (931 results, 0 failures). Do not rewrite or revert it. Only `compiler/driver/pipeline.ax` and
`compiler/obj/writer.ax` change.

1. **Overlays of 4 GiB or more in a COFF object (F5, and the overlay half of F4).** Code uses the literal address of an overlay; no relocation names its symbol (checked with `objdump -r`).
   So the symbol is left out of the object model when the model becomes COFF and the address does not fit:
   - new field `coff_container: bool` in `PipelineCtx` (next to `hardening_flags`; false in `pipeline_ctx_init`);
   - `driver_execute_build_into_ctx`: `ctx.coff_container = eff_kind != ARTIFACT_EXE;` just before `let mut rc: i32 = AX_EXIT_OK;` (an executable with fixed items is always linked
     from the `ObjModel`: `pinned_model`, or `--format bin`);
   - `pipe_emit_fixed_overlay`, before `objmodel_add_absolute_symbol_bytes`:
     ```
     if ctx.coff_container && addr > 0xFFFFFFFFu64 && objmodel_find_symbol_bytes(view(*obj), name.ptr, name.len).v == 0u32 {
         return;
     }
     ```
     If something did name the symbol, it is added as today and step 2 reports 347.
2. **One conversion function (F4).** Add to `pipeline.ax`, and make it the only place in `compiler/driver` that calls `coff_write_to_buf`:
   ```
   fn pipe_model_to_coff(ctx: mut_view<PipelineCtx>, obj: view<ObjModel>, out: mut_view<CoffBuf>) -> bool
   ```
   It calls `linker_check_coff_representable(obj, sink)` and returns false when that fails; then `coff_write_to_buf`; when that fails (more than 65279 sections, 4 GiB of contents, 9999999 bytes of
   names) it reports `AX_LINK_IMAGE_TOO_LARGE` through `emit_driver_diag_text` with the text `object too large for COFF (at most 65279 sections, 4 GiB, 9999999 bytes of symbol names); split the module`.
   So false always comes with a diagnostic. Callers, all of them (line numbers of the main tree on 2026-12-23):

   | Line | Path | Change |
   |---|---|---|
   | 5866 | `inspect --emit=obj` | call the helper |
   | 13778 | `--low-memory` per-module object (`uctx_ptr`) | helper into a `CoffBuf`, then `pe_write_buf_to_path_bytes`; free the buffer |
   | 14012, 14061 | `--kind lib`, both member writers | call the helper (this is F4) |
   | 14232 | multi-module objects | call the helper |
   | 14269-14281 | `--emit obj` / `--kind obj` | helper once into a `CoffBuf`; then `coff_buf_put_bytes` to `out_artifact` and/or `pe_write_buf_to_path_bytes`; the separate check goes away |
   | 14377 | COFF copy for a multi-input or DLL link | call the helper instead of the `&&` pair |

   Then remove the unused imports `coff_write_path_bytes` and, outside the helper, `linker_check_coff_representable`.
3. **`coff_write_path_bytes` in `compiler/obj/writer.ax`** ignores the result of `coff_write_to_buf` (through `coff_encode_bytes`): when the writer refuses, it creates an empty file and returns true.
   Call `coff_write_to_buf` directly and return false before `open`. (Found in this unblock; the same kind of silent failure as F4, today reachable with more than 65279 sections.)

No other path makes COFF from an Axiom module: `compiler/link/import.ax:1225` writes the compiler's own runtime object, `coff_write_archive_to_buf` and `coff_write_lib_*` take finished
bytes, and `linker_load_objmodel*` reads the model without a COFF copy.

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
- 2026-12-23 10:21:36 block: QA round 2 FAIL: F4 (--kind lib with an address >= 4 GiB fails without a diagnostic), F5 (--kind dll with an overlay >= 4 GiB refused, HEAD builds it); layout F1/F3 pass, gate 931/0 fail
- 2026-12-23 10:28:42 unblocked (cycle 1): one short round: ADR-0065 D7, D8; section 'Remaining work'
- 2026-12-23 10:31:18 started (attempt 1) T528a-impl
- 2026-12-23 orchestrator: gate after unblock FAIL round 0 (F6 base relocation for ADDR64 to an absolute symbol in a DLL; F7 undefined-symbol text for an overlay >= 4 GiB named by an extra input). Decision: fix both here (compiler/link is open for F6); D8 stays as written. Follow-ups for the architect: @export on an overlay static, --kind obj with several modules, unwritable output path without message.
- 2026-12-23 19:05:28 accepted by QA -> done
