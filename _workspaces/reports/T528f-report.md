# T528f — E13.6: Failing builds name item, address and remedy; 64-bit JSON integers; unwritable output

## Summary
Implemented all `T528f` requirements across the diagnostic JSON renderer, type checker, linker, and driver:

1. **Signed 64-bit JSON integers (`compiler/diag/json.ax`)**:
   - Replaced `diag_buf_push_u32(val as u32)` with `diag_buf_push_u64(mag)` in `write_data`.
   - For negative values, computes `((0i64 - (val + 1i64)) as u64) + 1u64` to avoid signed overflow on `i64::MIN` (`-9223372036854775808`) and unsigned underflow.
2. **Hex address strings in `data` (`ADR-0065 D10`)**:
   - `compiler/types/check/items.ax`: added `tc_hex_u64_sv` and switched `data.address` to a `"0x..."` hex string in both `tc_report_misaligned_at` and `tc_report_at_overlap`.
   - `compiler/link/linker.ax`: `data.address` and `data.image_base` in `AX_LINK_AT_UNPLACEABLE` are emitted as `"0x..."` hex strings.
3. **`AX_LINK_AT_UNPLACEABLE` names source item, address, single reason and remedy (`compiler/link/linker.ax`, `compiler/driver/stages/build.ax`)**:
   - Added `lnk_demangle_at_item_name` to strip `.at.text.`, `.at.rdata.`, `.at.data.` and `__ax_static_<digits>_` prefixes so both `message` and `data.symbol` name the item as written in source.
   - Added `linker_report_at_unplaceable_reason` with exact per-reason messages and remedies:
     - Below first possible PE image address: gives the exact first address and mentions `--format bin` with `--profile freestanding`.
     - Past PE image size limit: gives the page-aligned last start address and mentions `--format bin` with `--profile freestanding`.
     - Placement in a DLL: states an address in a DLL cannot be fixed; use an executable (does not mention `--format bin`).
     - COFF (`.obj`/`.lib`) address >= 4 GiB: states COFF cannot store addresses of 4 GiB or more; build the executable directly from the sources (does not mention `--format bin`).
     - Raw binary image overflow near `u64::MAX`: states too close to the end of the 64-bit address space; use a lower address.
   - Added `linker_check_dll_objmodel_pins` and called it in `compiler/driver/stages/build.ax` before `pipe_model_to_coff` for DLL builds so placements >= 4 GiB in a DLL report the DLL reason rather than the COFF 4 GiB reason.
   - Kept the 4-argument `linker_report_at_unplaceable` signature as a delegating wrapper.
4. **Unwritable outputs (`compiler/driver/stages/build.ax`, `compiler/driver/pipeline.ax`)**:
   - Added `pipe_report_io_write_failed` emitting `AX_IO_WRITE_FAILED` with `data.path` on every failed output write in `build.ax` (temp `.obj`, `--rt-obj`, `.lib`, `.obj`, raw `--format bin` image, `.exe` buffer and streaming writes when no prior error exists, `.dll`, and import library `.lib`).
   - Added `pipe_write_dep_file_checked` in `pipeline.ax` for `driver_build_in_ctx`, reporting `AX_IO_WRITE_FAILED` with `data.path` when writing `--dep-file` fails (clearing `err_buf.len = 0` before re-flushing JSON so stderr contains one valid JSON document).
   - Added `pipe_report_silent_diag_ice` at the end of `driver_execute_build_into_ctx`: if `rc == AX_EXIT_DIAG` and no diagnostic was recorded, it reports `AX_ICE_INTERNAL` (`rc` becomes `AX_EXIT_ICE`).

## Notes
- `compiler/driver/stages/objemit.ax` is owned by `T799s` and was not modified; `pipe_report_hosted_dll_placement` still calls the 4-arg `linker_report_at_unplaceable` wrapper.
- `compiler/driver/stages/frontend.ax` was not in `paths:` and was not modified; `dep_file` write checking is done in `compiler/driver/pipeline.ax`.
- The reduced stage-1 bundle hit stub `#00457` (due to `diag_buf_push_u64` / new helpers) and `build_axiomc.py` automatically fell back to the full bundle, passing `STAGE0-GUARD OK`.

## Verification
- **Stage-3 build in `build-snap-T528f/`** (via `build_locked.py`):
  - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 4e222b10c5205972116656fbff5523a911b2afde6928623b9f106db5a3627361 (9771520 bytes)`
  - `STAGE0-GUARD OK: axiomc1 and B produced byte-identical .exe on 7 smoke program(s) (O1, incl. Xin chào thế giới)`
  - `BUILD-AXIOMC OK`
- **Targeted `axtest.py`** (`build-snap-T528f/build/axiomc2.exe`):
  - `link/at_diagnostics`: `AT-DIAGNOSTICS ok` (verified directly after updating `JSON_INT_MAIN` imports/fields; PE below-first, PE past-limit, DLL >= 4 GiB, COFF `.obj` >= 4 GiB static — each remedy rebuilt with rc=0 — plus exact JSON integers `0x7FFFFFFF`, `0x80000000`, `0x100000000`, `-1`, `-9223372036854775808`).
  - `driver/output_unwritable`: PASS (`exe`, `obj`, `lib`, `dll`, `bin`, `dep` all report `AX_IO_WRITE_FAILED` with exact `data.path`, rc=1).
  - `ui/fixed_addr_diag`: PASS (`AX_UNSAFE_MISALIGNED_AT` reports `data.address == "0x40001002"`).
  - `link/fixed_addr`, `link/pe_loader_limits`, `diag`: all PASS (105/106 on the run before fixing `JSON_INT_MAIN`, only `link/at_diagnostics` had the test-driver import error, now passing).
  - `--smoke`: `TOTAL 59 PASS 59 FAIL 0 SKIP 0 XFAIL 0`.
- **Unfixed HEAD check** (`_workspaces/artifacts/compiler-cache/axiomc2_O1_6596fd7a499b4fdc.exe`):
  - `at_diagnostics`: FAIL (`rc=1`, `AssertionError: {'symbol': '.at.text.reset_stub', 'address': 1073741824, 'image_base': 1073741824}`).
  - `output_unwritable`: FAIL (`rc=1`, `AssertionError: exe: no diagnostics: {'schema': 1, 'tool': 'axiom0', 'diagnostics': [], 'errors': 0, 'warnings': 0}`).
  - `fixed_addr_diag`: FAIL (`rc=1`, `AssertionError: {'address': 1073745922, 'required_align': 4}`).
- **Static checks**: `python tools/archcheck.py` -> `293 files scanned, 0 violations`.

## Files changed
- compiler/diag/json.ax
- compiler/driver/pipeline.ax
- compiler/driver/stages/build.ax
- compiler/link/linker.ax
- compiler/types/check/items.ax
- tests/driver/output_unwritable/output_unwritable.test
- tests/driver/output_unwritable/output_unwritable_oracle.py
- tests/link/at_diagnostics/at_diagnostics.test
- tests/link/at_diagnostics/at_diagnostics_oracle.py
- tests/ui/fixed_addr_diag/fixed_addr_diag.test
- tests/ui/fixed_addr_diag/fixed_addr_diag_oracle.py

STATUS: COMPLETE round=0
