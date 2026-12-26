# T528e Report — PE images without pins obey the loader limits

## Summary
Implemented ADR-0065 D9 for PE32+ images without pins in `compiler/link/linker.ax`:
1. **`linker_assign_rvas` (unpinned branch):** Computes the first section RVA from the final `SizeOfHeaders` rounded up to `sec_align` by reusing `lnk_first_section_rva(ctx.num_sections)` (when using default alignments, with the aligned formula for non-default alignments). Images with 94 or fewer sections stay at first RVA `0x1000` (byte-identical).
2. **Single size limit (`LNK_IMAGE_SIZE_LIMIT = 0x77000000u64`):** Removed `LNK_PE_LOADER_IMAGE_LIMIT` and replaced all 4 uses with `LNK_IMAGE_SIZE_LIMIT`. Updated `linker_report_image_too_large` to format `LNK_IMAGE_SIZE_LIMIT` (`1996488704`) dynamically into the message instead of hardcoded `2147483648`; `data.limit` uses `LNK_IMAGE_SIZE_LIMIT`.
3. **Section count limit (`> 65535` sections):** Added `linker_report_too_many_sections` and checked `ctx.num_sections > LNK_PE_MAX_SECTIONS` in `linker_check_image_size`, reporting `AX_LINK_IMAGE_TOO_LARGE` (`data.num_sections`, `data.limit = 65535`) instead of truncating `NumberOfSections` to `u16`.
4. **No section added after RVA assignment (DLL bug fix):** Audited all 5 callers of `linker_assign_rvas` (`linker_finalize_with_archives_to_dest`, `pe_link_dll_multi_objs_and_libs_to_buf`, `linker_finalize_v2_to_dest`, `linker_finalize_freestanding_v2_to_dest`, `linker_finalize_dll_v2_with_archives_to_buf`). In `linker_finalize_dll_v2_with_archives_to_buf`, `.reloc` (canonical rank 10) was previously created before `linker_sort_sections_canonical`, placing it before custom `@section` entries (rank 50) so that `.reloc` (size 0 at RVA assignment) overlapped the first custom section and corrupted `SizeOfImage`. Moved `.reloc` creation to after `linker_sort_sections_canonical`, keeping DLLs without custom sections byte-identical while ensuring `.reloc` is always last. Also added a post-`pe_populate_reloc_section` `linker_check_image_size` check in both DLL linkers.
5. **Header validation before writing (`AX_ICE_INTERNAL`):** Added `lnk_report_loader_ice` and ran `lnk_loader_accepts` on the finished header bytes of every PE image before writing the first byte:
   - `linker_emit_pe_image_stream` (unpinned branch): reports `AX_ICE_INTERNAL` and writes nothing if `lnk_loader_accepts` returns false (pinned branch keeps T528a's `AX_LINK_AT_UNPLACEABLE` reporting).
   - `linker_emit_dll_pe_image_hardened`: accepts `diag: *mut DiagSink`; clears `out`, reports `AX_ICE_INTERNAL`, and returns false if `lnk_loader_accepts` returns false.
6. **Tests:**
   - Added `tests/link/pe_loader_limits/` verifying freestanding EXE, hosted EXE, and DLL at exact `NumberOfSections` in `{93, 94, 95, 96, 97, 195, 196, 197, 198}` (loader rules 1-4 + runtime execution / `WinDLL` call), plus extra `.obj`, `-O1`, and `--hardened` variants at 96 and 197 sections, plus exact `SizeOfImage == 0x77000000` (loads & runs) and `0x77001000` (`AX_LINK_IMAGE_TOO_LARGE`, rc=1, `data.limit == 0x77000000`, message contains `1996488704`, no output file).
   - Updated `tests/link/reloc_range/reloc_range_oracle.py` cases 2a and 3 from the old `0x80000000` / `2147483648` limit to `0x77000000` / `1996488704`.

## Search for old limit references (`2147483648` / `0x80000000`)
Searched `tests/` excluding `tests/encode/`: the only test pinning the PE image size limit was `tests/link/reloc_range/reloc_range_oracle.py` (within `paths:`). No test outside `paths:` pins the old limit.

## Verification

### Failure on unpatched HEAD compiler
Ran `tests/link/pe_loader_limits/pe_loader_limits_oracle.py` against cached HEAD compiler `_workspaces/artifacts/compiler-cache/axiomc2_O1_7b9c8fc4bd99d8d8.exe`:
- `PE-LOADER-LIMITS FAIL: freestanding_95_std: section .text RVA 0x1000 != expected 0x2000` (rc=1).

### Stage 3 bootstrap build (`build-snap-T528e/`)
- `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 82540921d31c05d40c439f60e8217bc23ebf56f6ad1e1adc70a64452e4bf04b3`
- `STAGE0-GUARD OK: axiomc1 and B produced byte-identical .exe on 7 smoke program(s) (O1, incl. Xin chào thế giới)`

### Targeted `axtest.py` (`build-snap-T528e/build/axiomc.exe`)
Command: `python tools/axtest.py --compiler build/axiomc.exe --exclude-requires axiom0-internal --progress --verbose link/pe_loader_limits link/reloc_range link/fixed_addr_image link/dll/`
- `TOTAL 17 PASS 17 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`)
- All passed: `link/pe_loader_limits/pe_loader_limits.test`, `link/reloc_range/reloc_range.test`, `link/reloc_range/reloc_adversarial.test`, `link/fixed_addr_image/*` (9 tests), `link/dll/*` (5 tests).

### Smoke suite (`build-snap-T528e/build/axiomc.exe`)
Command: `python tools/axtest.py --compiler build/axiomc.exe --exclude-requires axiom0-internal --smoke --progress`
- `TOTAL 59 PASS 59 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`, seed `2452267204`).

### Static / harness checks
- `python tools/archcheck.py`: `archcheck: 292 files scanned, 0 violations`
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK` (optional guard hook warning only)

### Byte-identical check (<= 94 sections vs HEAD `axiomc2_O1_7b9c8fc4bd99d8d8.exe`)
54 / 54 byte-identical (52 `tests/run/*.ax` programs + 1 freestanding EXE + 1 DLL with matching basename `id_dll.dll`):
- `run_00_abi_compat_diff_edge_cases.exe` (28160 B)
- `run_01_semver_policy_enforcement.exe` (8704 B)
- `run_02_signature_capability_compat.exe` (8704 B)
- `run_03_struct_evolution_compat.exe` (9728 B)
- `run_04_symbol_version_coexistence.exe` (7680 B)
- `run_05_abi_stability_edge_cases.exe` (10240 B)
- `run_06_boundary_typeck_firewall.exe` (11264 B)
- `run_07_fingerprint_invariance_triple.exe` (10752 B)
- `run_08_opaque_handle_isolation.exe` (6144 B)
- `run_09_copy_array_mutation_isolation.exe` (26112 B)
- `run_10_huge_256k_default_stack.exe` (13824 B)
- `run_11_many_indirect_args_back_to_back.exe` (36864 B)
- `run_12_moved_non_copy_drop_order.exe` (13824 B)
- `run_13_recursion_64k_by_value.exe` (14336 B)
- `run_14_repro_256k_exact.exe` (5120 B)
- `run_15_pass_return_copy.exe` (14336 B)
- `run_16_qa_signed_pressure.exe` (36864 B)
- `run_17_qa_sizes_1_8.exe` (83968 B)
- `run_18_qa_sizes_9_16.exe` (118272 B)
- `run_19_repro.exe` (4096 B)
- `run_20_size12_tail4.exe` (6144 B)
- `run_21_tuple_and_array.exe` (16384 B)
- `run_22_u16_arrays.exe` (7680 B)
- `run_23_u8_arrays.exe` (8192 B)
- `run_24_array_rotate.exe` (16896 B)
- `run_25_async_rotate.exe` (16896 B)
- `run_26_enum_payload.exe` (8192 B)
- `run_27_mir_spill_only_on_overlap.exe` (3072 B)
- `run_28_pointer_dest.exe` (8192 B)
- `run_29_qa_alias_ptr_fields.exe` (4096 B)
- `run_30_qa_alias_ptr_suffix.exe` (6144 B)
- `run_31_qa_closure_nested_loop.exe` (9216 B)
- `run_32_qa_drop_swap_once.exe` (8704 B)
- `run_33_struct_swap.exe` (6144 B)
- `run_34_tuple_swap.exe` (4096 B)
- `run_35_ai_patch_gate_and_axmeta_strip.exe` (6144 B)
- `run_36_layout_and_container_meta.exe` (8704 B)
- `run_37_semantic_fact_graph_and_effects.exe` (8192 B)
- `run_38_array_basics.exe` (7680 B)
- `run_39_array_bounds.exe` (2560 B)
- `run_40_array_bounds_neg.exe` (3072 B)
- `run_41_array_zero.exe` (2560 B)
- `run_42_qa_array_bounds_write.exe` (2560 B)
- `run_43_qa_nested_array_bounds.exe` (3072 B)
- `run_44_qa_nested_arrays.exe` (4096 B)
- `run_45_copy_bindings_args_return.exe` (14336 B)
- `run_46_large_and_edge.exe` (9728 B)
- `run_47_nested_and_field.exe` (13312 B)
- `run_48_qa_copy_aggregates.exe` (10752 B)
- `run_49_qa_drop_array_once.exe` (7680 B)
- `run_50_qa_generic_closure.exe` (8704 B)
- `run_51_zero_len.exe` (3584 B)
- `freestanding_fs_min.exe` (1536 B)
- `id_dll.dll` (4096 B, same output basename in separate directories)

Note: full `taskgate.py` was not run in `impl` per the `AGENTS.md` optimization rule (QA runs full `taskgate.py` in the clean snapshot).

## Files changed
- compiler/link/linker.ax
- tests/link/pe_loader_limits/pe_loader_limits.test
- tests/link/pe_loader_limits/pe_loader_limits_oracle.py
- tests/link/reloc_range/reloc_range_oracle.py

STATUS: COMPLETE round=0
