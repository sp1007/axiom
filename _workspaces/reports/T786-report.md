# T786 report

## Summary
Implemented ADR-0064 D4 / SPEC-76 `AXS-MEM-006` streaming object consumption and section-by-section PE32+ emission, plus the 300 MiB large-image test (`tests/link/large_image`):

1. **Direct `ObjModel` linking (`compiler/link/linker.ax`, `compiler/link/pe.ax`, `compiler/driver/pipeline.ax`)**:
   - Added `linker_load_objmodel` (read-only view, no COFF serialise/parse copy) and `linker_load_objmodel_consume` (adopts `ObjModel` section buffers directly into empty `MergedSection`s via `linker_adopt_section_data` with `data_align = 1`, zero section byte copy).
   - Replaced the `coff_encode_bytes` + `pe_link_coff_buffers_to_buf_hardened` path in `pe_link_objmodel_to_buf_hardened` with direct `ObjModel` loading, and added `pe_link_objmodel_to_file_hardened` for the CLI single-object `.exe` path (`out_artifact == null && write_to_disk`).
   - Preserved `IMAGE_SCN_LNK_NRELOC_OVFL` characteristics and inline COFF relocation addend semantics so output binaries are 100% byte-identical to the previous path.
2. **Streaming PE32+ writer (`PeSink`, `linker_emit_pe_image_stream`)**:
   - Unified buffer and file output behind `PeSink` (`is_file` / `buf`). All existing `*_to_buf` APIs stay intact on top of the exact same writer.
   - Split T785's checked relocation helper into `linker_compute_reloc_patch` (shared by both in-place `linker_patch_reloc` and streaming `linker_resolve_all_patches`). All symbol resolution, range checks (`AX_LINK_RELOC_OUT_OF_RANGE`), and `SizeOfImage` checks (`AX_LINK_IMAGE_TOO_LARGE`) run BEFORE opening the output file so link errors still produce no output.
   - Writes PE headers, then streams each section through a bounded chunk buffer (`min(max_section_size, 1 MiB)`, avoiding 1 MiB overhead on small programs like `hello.ax`), patching resolved relocations (including patches straddling a 1 MiB chunk boundary) into the chunk buffer and freeing each `MergedSection.data` (`linker_section_free_data`) immediately after writing. `.pdata` patches are applied and sorted by `BeginAddress` before streaming.
3. **Streaming large external `.obj` loader (`linker_try_stream_load_coff_file_v2`) & exact large-section growth**:
   - In `compiler/link/pe.ax`, `linker_append_section_data_pad` and `linker_reserve_section_slot` allocate exact `new_size` for sections >= 1 MiB (preventing 300 MiB -> 512 MiB power-of-2 overshoot).
   - In `pe_link_multi_objs_and_libs_to_dest_hardened` / `pe_link_multi_objs_and_libs_to_file_hardened`, external `.obj` files > 4 MiB in standard COFF layout stream section raw data directly from disk into `MergedSection` without allocating a full-file buffer, reading only the small reloc/symbol/string tail; smaller `.obj` buffers are freed immediately after loading rather than retained in `file_bufs`.
4. **300 MiB large-image test (`tools/gen_coff_obj.py --mode large`, `tests/link/large_image/`)**:
   - Added `--mode large` to `tools/gen_coff_obj.py` streaming a 300 MiB deterministic pseudo-random `.rdata` section + 4 MiB `.text` blob (including a `REL32` relocation straddling the 1 MiB streaming chunk boundary and a tail function at `4 MiB - 16`) without holding 300 MiB in Python RAM.
   - `tests/link/large_image/large_image_oracle.py` links an Axiom `main` against `large.obj` with `--mem-report`, enforces ADR-0064 D2 B7 (`peak_rss <= 300 + 64 + 8 = 372 MiB`), executes the ~304 MiB PE32+ binary to verify the exact 64-bit FNV-1a checksum (`7db61f73b25d8775`) on stdout, and cleans up all temporary files.

### Linker Peak Memory Before / After (Windows-11-10.0.26100-SP0, 8 CPUs, 16 GB RAM, `-j 1`, ~8.5-9.9 GB free RAM at measurement time, no other heavy builds running)

| Workload | Metric | Before (HEAD `c0a25c8`) | After (T786) | Delta | Budget / Status |
|---|---|---|---|---|---|
| `tests/link/large_image` (300 MiB `.rdata` + 4 MiB `.text`, `--mem-report`) | Peak RSS | 1562.3 MB | 325.2 MB | -1237.1 MB (-79.2%) | <= 372.0 MB (B7) **PASS** |
| `tests/link/large_image` | `heap_peak` | 1556.5 MB | 312.5 MB | -1244.0 MB (-79.9%) | **PASS** (wall 16s -> 11s) |
| Self-build external `.obj` load/validate (`22.3 MB` `axiomc` `.obj`, `--mem-report`) | Peak RSS / `heap_peak` | 75.5 MB / 77.5 MB | 71.0 MB / 72.5 MB | -4.5 MB / -5.0 MB | Lowered |
| Self-build `axiomc2 -> axiomc3` (`-O1`, `build_axiomc.py --stage 3`, whole-program peak dominated by frontend/MIR) | Peak RSS (commit) | 1540.5 MB | 1551.8 MB | +11.3 MB (+0.7%, within noise) | <= 2048 MB (M1) **PASS** |
| Fixed-point byte-identity (`SEED-A` built by BEFORE vs `STAGE2`/`STAGE3` built by AFTER) | `sha256` (`12,329,984` B) | `8225503306af60be` | `8225503306af60be` | 0 bytes | **BYTE-IDENTICAL** |

Note on `tests/perf/memory/baseline.json`: B1-B5 whole-program peaks occur before the link step (frontend/MIR), so deterministic `heap_peak_bytes` on B1-B4 matched the existing baseline (`+0.0%`); no baseline update was needed.

## Files changed
- compiler/driver/pipeline.ax
- compiler/link/linker.ax
- compiler/link/mod.ax
- compiler/link/pe.ax
- tests/link/large_image/large_image.test
- tests/link/large_image/large_image_oracle.py
- tools/gen_coff_obj.py

## Tests
All builds and tests ran in the clean snapshot `build-snap-T786/`:
- `python tools/build_axiomc.py --stage 3 --out build`: PASS (`FIXED-POINT (O1) OK`, `sha256(axiomc2_O1) == sha256(axiomc3_O1) == 8225503306af60beeb0f16c1021945a052df9b4c07f573b5cf7c82f2bd5c931a`, `STAGE0-GUARD OK` byte-identical on 6 smoke programs).
- `python tools/axtest.py --compiler build/axiomc2.exe -j 1 tests/link/large_image`: `TOTAL 1 PASS 1 FAIL 0` (direct oracle run: `rss_mb=325.2 heap_peak_mb=312.5 limit_mb=372.0 checksum=7db61f73b25d8775`).
- `python tools/memgate.py --corpus full --compiler build/axiomc2.exe --build-log build/t786_stage3.log`: `MEMGATE PASS (7 workload(s))` (M1 active).
- `python tools/axtest.py --compiler build/axiomc2.exe -j 2 tests/link tests/perf/memory`: `TOTAL 165 PASS 164 FAIL 1`. The single failure (`link/dll/qa_dll_boundary.test`: `expected sole bare export ['bare_impl_fn'], got [('bare_impl_fn_2147483648', 1, 4480)]`) is pre-existing at HEAD `c0a25c8` — verified by running `qa_dll_boundary_oracle.py` directly against the cached HEAD compiler `_workspaces/artifacts/compiler-cache/axiomc2_O1_3f331fbb45cea46e.exe`, which fails with the identical error.
- `python tools/axtest.py --compiler build/axiomc2.exe -j 2 --smoke`: `TOTAL 59 PASS 59 FAIL 0`.
- `python tools/archcheck.py`: `279 files scanned, 0 violations`.
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T786`: PASS (7 files, all under `paths:`).
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`.

## Spec deviations
none

## Follow-ups
- Pre-existing HEAD failure observed in `tests/link/dll/qa_dll_boundary.test` (`bare_impl_fn_2147483648` export name suffix), reproducible identically on HEAD `c0a25c8` compiler `axiomc2_O1_3f331fbb45cea46e.exe` (unrelated to T786).

STATUS: COMPLETE round=0
