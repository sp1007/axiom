# T528d — E13.6: Fixed-address linking hygiene

## Summary
Closed the remaining T528a-qa notes across the linker, COFF writer/readers, and driver CLI:

1. **No writable+executable PE page merge (`ADR-0065 D6`, `compiler/link/linker.ax`)**:
   - Added `AT_REASON_PE_WX: u32 = 6u32` and its diagnostic text in `linker_report_at_unplaceable_reason` explaining that the pinned item shares a PE page with another pinned item (making the section both writable and executable) and advising to put them on different pages or use `--format bin` with `--profile freestanding`.
   - In `linker_layout_pinned_for_pe`, rejects any page group whose combined `characteristics` have both `IMAGE_SCN_MEM_WRITE` and `IMAGE_SCN_MEM_EXECUTE` with `AX_LINK_AT_UNPLACEABLE` (`data.symbol`, `data.address`, `data.image_base`).
   - Updated `tests/link/fixed_addr_image/fixtures/qa_order.ax` and `tests/link/fixed_addr_image/qa_image_adversarial_oracle.py` so `TABLE` (`static mut`) sits at `0x1_4100_3ff0` instead of sharing `first`'s executable page `0x1_4100_2000`.
2. **Structured `AX_LINK_AT_OVERLAP` (`SPEC-55 AXS-ADR-023`, `compiler/link/linker.ax`)**:
   - Added `linker_report_at_overlap` and `lnk_merged_sec_name` and switched both overlap branches in `linker_check_pinned_overlaps` to use it.
   - Emits `data.symbol_a`, `data.symbol_b`, and `data.address` (hex string per `ADR-0065 D10`) with source-demangled item names via `lnk_demangle_at_item_name`.
   - Removed the duplicate `AX_LINK_AT_OVERLAP: ` prefix from the message text so the code prints once.
3. **COFF relocation `VirtualAddress` of pinned sections (`compiler/obj/writer.ax`, `compiler/link/linker.ax`)**:
   - `compiler/obj/writer.ax`: adds the pinned section's `VirtualAddress` (`pinned_vma as u32`) to each emitted relocation entry's `VirtualAddress` (the overflow placeholder entry keeps the relocation count). Unpinned sections (`VirtualAddress == 0`) remain byte-identical.
   - `compiler/link/linker.ax`: all three COFF relocation readers (standard reader, v2 provenance reader, and streaming reader) subtract `shdr.virtual_address` when `coff_section_chars_pinned(shdr.characteristics)` is true and reject underflowing offsets (`(rel.virtual_address) < sec_rel_base`) as `AX_LINK_BAD_OBJECT`.
4. **`--format` in usage text (`compiler/driver/opts.ax`, `compiler/driver/pipeline.ax`)**:
   - Added `driver_append_format_usage` in `opts.ax` appending `\nbuild options:\n  --format <fmt>  output image format (pe, bin)\n`.
   - Appended it from `driver_run_args` in `pipeline.ax` on `help`, no-arg / unknown-command usage, and `--format` on non-`build` commands, keeping `driver_format_usage` byte-identical to frozen `axiom0 help` so `tests/selfhost/driver/qa_driver_cli_and_project.ax` stays green.
   - Imported `CMD_NONE` in `compiler/driver/pipeline.ax`.

## Notes
- `selfhost/obj_link_driver/qa_obj_link_driver_diff.ax` fails with `exit code 113` in both `[native]` and `[native-O1]` on our compiler **and identically on the unfixed HEAD compiler** (`_workspaces/artifacts/compiler-cache/axiomc2_O1_fe1d8dec7985d244.exe`, `TOTAL 2 PASS 0 FAIL 2`), so it is pre-existing on HEAD `7b812eba` and not caused by `T528d`.
- In `link_hygiene_oracle.py`, the separate `.obj` emit (`pinned_mod.obj`) adds a 1-byte `.rdata` placeholder aligned to 16 bytes before `.text`, shifting `.text` by 16 bytes relative to a single-invocation build; the oracle verifies that both `direct.bin` and `relink.bin` resolve the `CALL rel32` to the `helper` prologue and have identical section bytes from `helper` through the end of the image, and `objdump -dr` shows the relocation at `0x800101c` inside the `call` instruction at `0x800101b`.
- The reduced stage-1 bundle hit stub `#00457` (same as `T528f`) and `build_axiomc.py` automatically fell back to the complete bundle, passing `STAGE0-GUARD OK`.

## Verification
- **Stage-3 build in `build-snap-T528d/`** (via `build_locked.py`):
  - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == e5646b353f8fac9907ee826acb2c19327dcc2ee773267c6f6a71cdcddd4830b3 (9778176 bytes)`
  - `STAGE0-GUARD OK: axiomc1 and B produced byte-identical .exe on 7 smoke program(s) (O1, incl. Xin chào thế giới)`
  - `BUILD-AXIOMC OK`
- **Targeted `axtest.py`** (`build-snap-T528d/build/axiomc2.exe`):
  - Initial run (`tests/link/fixed_addr`, `tests/link/fixed_addr_image`, `tests/link/at_diagnostics`, `tests/link/pe_loader_limits`, `tests/obj`): `TOTAL 55 PASS 51 FAIL 4` (`WEAK-NATIVE 0`). The 4 failures were:
    - `link_hygiene.test` (manifest directive syntax fixed -> re-run PASS).
    - `qa_image_order.test` (fixture placed `TABLE` on `first`'s executable page -> moved to `0x1_4100_3ff0` -> re-run PASS).
    - `selfhost/obj_link_driver/qa_obj_link_driver_diff.ax` `[native]` and `[native-O1]` (exit 113; verified identical failure on unfixed HEAD cached compiler `axiomc2_O1_fe1d8dec7985d244.exe`).
  - Re-run of `link_hygiene.test` + `qa_image_order.test`: both PASS (`0 WEAK-NATIVE`).
  - `--smoke`: `TOTAL 58 PASS 58 FAIL 0 SKIP 0 XFAIL 0`.
- **Unfixed HEAD check** (`_workspaces/artifacts/compiler-cache/axiomc2_O1_fe1d8dec7985d244.exe`):
  - `python tests/link/fixed_addr_image/link_hygiene_oracle.py _workspaces/artifacts/compiler-cache/axiomc2_O1_fe1d8dec7985d244.exe` -> exit 1 (`LINK-HYGIENE failed: 11`: W+X same-page PE passed with `rc=0`, `AX_LINK_AT_OVERLAP` had empty `data` `{}` and printed the code twice, COFF reloc `VirtualAddress` was `0x1c` instead of `0x800101c`, relinked `.obj` differed, and `--format` was absent from `help`).
- **Static checks**: `python tools/archcheck.py` -> `293 files scanned, 0 violations`.

## Files changed
- compiler/driver/opts.ax
- compiler/driver/pipeline.ax
- compiler/link/linker.ax
- compiler/obj/writer.ax
- tests/link/fixed_addr_image/fixtures/qa_order.ax
- tests/link/fixed_addr_image/link_hygiene.test
- tests/link/fixed_addr_image/link_hygiene_oracle.py
- tests/link/fixed_addr_image/qa_image_adversarial_oracle.py

## Round 1
Fixed QA round 0 Finding 1 (`_workspaces/reports/T528d-qa.md`):

- **Root cause**: `driver_run_args` appended `--format` usage text unconditionally, breaking `qa_driver_commands_a` in `selfhost/driver/qa_driver_full_interp.ax` and `selfhost/driver/qa_driver_full_native.ax`, which compare `driver_run_args` output byte-for-byte against the frozen 458-byte `axiom0` help blob.
- **Fix (`compiler/driver/pipeline.ax`)**: Split `driver_run_args` into `driver_run_args_impl(args, argc, out_buf, err_buf, show_format_help: bool)`.
  - `driver_run_args` calls `driver_run_args_impl(..., false)`, preserving exact byte-for-byte `axiom0` help parity.
  - `driver_main` (the outer `axiomc` CLI entrypoint) calls `driver_run_args_impl(..., true)`, so `axiomc help`, `axiomc --help`, no-arg / unknown-command usage, and `--format` on non-`build` commands continue to print `--format`.
- **Verification**:
  - Stage-3 build in `build-snap-T528d/` (via `build_locked.py`):
    - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 53cbb8dec822dcb6c218534876041d167e5561c3b2966e7ac8606eb8cf366ab2 (9814528 bytes)`
    - `STAGE0-GUARD OK: axiomc1 and B produced byte-identical .exe on 7 smoke program(s) (O1, incl. Xin chào thế giới)`
    - `BUILD-AXIOMC OK`
  - Targeted `axtest.py` (`build-snap-T528d/build/axiomc2.exe`):
    - `tests/selfhost/driver`, `tests/link/fixed_addr_image/link_hygiene.test`, `tests/link/fixed_addr`, `tests/driver`: `TOTAL 110 PASS 108 FAIL 2 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`). Every `selfhost/driver` test (`qa_driver_full_interp.ax`, `qa_driver_full_native.ax`), `link_hygiene.test`, `link/fixed_addr`, and `driver` passed. The only 2 failures are the pre-existing `selfhost/obj_link_driver/qa_obj_link_driver_diff.ax` (`exit code 113` in `[native]` and `[native-O1]`, verified identically failing on unfixed HEAD `axiomc2_O1_fe1d8dec7985d244.exe`).
    - `--smoke`: `TOTAL 61 PASS 61 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`).
  - Static checks: `python tools/archcheck.py` -> `293 files scanned, 0 violations`; `taskctl.py changes T528d` -> 0 `REFUSED`.

STATUS: COMPLETE round=1
