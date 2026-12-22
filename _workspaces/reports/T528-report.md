# T528 Report — E13.6 COFF/PE absolute symbols, pinned VMA sections, flat raw-image writer (library) and hosted fixed-address lowering

## Summary
This task delivers (a) the object-model and linker support for `@at` / `@addr` as a library (absolute symbols, pinned VMA sections, pinned-section overlap detection, flat raw-binary image writer) and (b) the hosted native lowering of constant and dynamic fixed-address statics and functions, so that the four `tests/run/fixed_addr_oracle` catch-up tests and `tests/link/fixed_addr` pass natively. Emission from freestanding `@at` source, the `--format bin` CLI, PE placement of pinned sections and sized absolute-symbol overlap are NOT delivered here; they belong to T528a (ADR-0065). Nothing in the driver or backend calls the raw-image or pinned-section functions yet.

### Object model / linker (library)
- `compiler/obj/coff.ax`, `writer.ax`, `mod.ax`: `AX_SEC_ID_ABSOLUTE` sentinel, `IMAGE_SYM_ABSOLUTE` (`SectionNumber = -1`) symbols (`objmodel_add_absolute_symbol*`), sections with an explicit pinned VMA (`has_pinned_vma` / `pinned_vma`, `objmodel_add_pinned_section_bytes`, `objmodel_set_section_pinned_vma`); the COFF writer stores the pinned VMA in the section header `VirtualAddress` field and writes `-1` for absolute symbols.
- `compiler/link/pe.ax`, `linker.ax`, `mod.ax`: `AX_LINK_AT_OVERLAP` (141), absolute global symbols loaded from COFF and from `ObjModel`, pinned `MergedSection`, relocations against absolute symbols resolved to the exact address, `linker_check_pinned_overlaps` (run by `linker_apply_relocations`), `linker_emit_raw_binary_image` and `pe_link_raw_binary_coff_buffers_to_buf` / `pe_link_raw_binary_objmodel_to_buf` (flat image, `0x00` gap fill, unpinned sections follow the pinned range at 16-byte boundaries).

### Hosted native lowering (`compiler/lir/builder.ax`, SPEC-55 AXS-ADR-021)
- Item-scope constant-address `@at(A)` / `@addr(A)` `static` items with an initialiser are initialised natively (integer literal of a primitive integer type, or an array literal of integer literals / function items) in the per-module `__ax_init_placed_fn_slots` helper called by `main`.
- Addresses below 64 KiB use the shadow address `A ^ 2^44` (the nominal address is still what `static_addr` / `addr_of` / casts observe); constant integer-to-pointer casts are fixed-place candidates for any value when the module declares a literal placement below 64 KiB.
- The first backing of the UART0 page (`0x4000_1000`) stores `TX_READY` (1) at `+4` (SPEC-55 AXS-ADR-024 device model), so status-polling loops terminate natively.

### Tests
- `tests/link/fixed_addr/fixed_addr_coff_link.test` + `fixed_addr_coff_link_oracle.py`: runs the real `compiler/obj` + `compiler/link` (selfhost bundle assembly), writes COFF objects, checks them with a raw COFF parser and GNU `objdump -t` / `-h` (absolute symbols with `sec -1`, pinned `.at.data` at `VirtualAddress 0x1000`), links two objects into a 36-byte raw image (ADDR64 to the absolute symbol patched to `0x40001000`, gap fill, `.at.text` at offset `0x20`) and checks that overlapping pinned sections are rejected with `AX_LINK_AT_OVERLAP`.
- `tests/link/fixed_addr/native_roundtrip.ax`, `native_item_static_init.ax`: native `fn_addr(isr) == 0x2000_0000`, `static_addr` / `address_of` / `addr_of` round trips, dynamic `@addr(base + 0x100)`, item-scope initialised placements; stdout compared on interp, native, native-O1.
- Catch-up (ADR-0005): the line `// native-after: T528` was removed from `dynamic_base_offset.ax`, `uart_mmio_poll.ax`, `vector_table_and_rom.ax`, `volatile_uart_ops.ax` (nothing else changed in them). `grep -rn "native-after: T528" tests` prints nothing.

## Decisions
- PE image writer does NOT relocate sections to a pinned VMA (needs `VMA - ImageBase` RVAs from a new layout pass); pinned sections in a PE link are laid out normally. Placement is T528a (ADR-0065: a PE must not silently place a pinned section elsewhere).
- COFF `Value` / `VirtualAddress` are 32-bit: absolute values and pinned VMAs of 4 GiB or more are not representable in the COFF container (T528a, ADR-0065, rejects instead of truncating).
- COFF absolute symbols have no size, so overlap checking here covers pinned sections only (sized absolute symbols: T528a).
- ELF `SHN_ABS` out of scope (ELF writer is a later epic).

## Verification (all in snapshot `build-snap-T528`, fresh `taskctl.py snapshot T528` on HEAD c1f81f36; the 11 task source files are byte-identical in the main tree and the snapshot)
- Build: `python tools/build_axiomc.py --out build`, log `_workspaces/T528_r1_build.log`: `BUILD-AXIOMC OK` (`axiomc2.exe`, sha256 b1161dae12131f94...). The builder reused stage1 and stage2-O1 by input hash (`sources 6ae8fe49b4623d4b`, the 320 hashed source files are unchanged since the previous agent's last build), so the executables tested are exactly the ones built from these sources.
- Focused run, no cache, `-j 2`: `tests/link/fixed_addr` + `tests/run/fixed_addr_oracle`, log `_workspaces/T528_r1_focus.log`: `WEAK-NATIVE 0`, `TOTAL 19 PASS 19 FAIL 0 SKIP 0 XFAIL 0`. Per-leg detail in `_workspaces/T528_r1_oracle_verbose.log`: all four oracle tests PASS on `[interp]`, `[native]`, `[native-O1]` (`TOTAL 12 PASS 12`).
- Mutation proof (snapshot copy only, restored and compared byte-identical to the main tree): changing the expected stdout of `uart_mmio_poll.ax` from `1 1 1 1 | ...` to `1 1 1 2 | ...` makes interp, native and native-O1 all FAIL with a byte-level diff (`_workspaces/T528_r1_mutation.log`), so native stdout is really compared.
- Regression scope: `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --no-cache -j 2 link/ obj/ addr_native fixed_addr e13_1_unsafe_ffi_addr selfhost/link selfhost/obj selfhost/lir mir/unsafe freestanding`, run to completion on the final build, log `_workspaces/T528_r1_suite.log`:
  `WEAK-NATIVE 0` and `TOTAL 369 PASS 365 FAIL 0 SKIP 4 XFAIL 0`. The 4 SKIPs are the `requires: axiom0-internal` tests `link/link.test`, `link/local_symbols/local_symbols.test`, `link/local_symbols/qa_static_not_global.test`, `obj/cdriver_coff.test` (excluded by `--exclude-requires axiom0-internal`, as the task Notes prescribe).
- The QA task gate in the snapshot is run by the gate agent, not by this round.

## Files changed
- compiler/lir/builder.ax
- compiler/link/linker.ax
- compiler/link/mod.ax
- compiler/link/pe.ax
- compiler/obj/coff.ax
- compiler/obj/mod.ax
- compiler/obj/writer.ax
- tests/link/fixed_addr/fixed_addr_coff_link.test
- tests/link/fixed_addr/fixed_addr_coff_link_oracle.py
- tests/link/fixed_addr/native_item_static_init.ax
- tests/link/fixed_addr/native_roundtrip.ax
- tests/link/fixed_addr/pinned_zero_with_others.test
- tests/link/fixed_addr/pinned_zero_with_others_oracle.py
- tests/link/fixed_addr/qa_pinned_vma_zero.test
- tests/link/fixed_addr/qa_pinned_vma_zero_oracle.py
- tests/link/fixed_addr/qa_coff_4gib_not_truncated.test
- tests/run/fixed_addr_oracle/dynamic_base_offset.ax
- tests/run/fixed_addr_oracle/uart_mmio_poll.ax
- tests/run/fixed_addr_oracle/vector_table_and_rom.ax
- tests/run/fixed_addr_oracle/volatile_uart_ops.ax

## Round 1 (fix round after QA finding F1)
QA (`_workspaces/reports/T528-qa.md`, Round 0) found F1: `linker_load_coff_object_ex` used `VirtualAddress != 0` as the pin marker, so a section pinned at `@at(0x0)` (the vector table) lost its pin through a COFF object and `linker_emit_raw_binary_image` silently relocated it (forbidden by ADR-0065). The in-memory ObjModel path was right, so the two link paths disagreed. The same `!= 0` test existed in two loaders; a third (file-streaming) loader ignored pins altogether.

### Fix (at the cause: one marker, one rule)
- Pin marker: a reserved COFF section flag `AX_COFF_SCN_PINNED_VMA = 0x2000` in the section-header characteristics, plus the 32-bit VMA in `VirtualAddress`. It cannot alias address 0. Defined with the helpers `coff_section_chars_pinned` / `coff_section_chars_strip_pin` in `compiler/obj/coff.ax` and re-exported by `compiler/obj/mod.ax`.
- Why 0x2000 and not the first choice 0x10: GNU `objdump` rejects an object whose section has flag 0x10 (STYP_COPY), 0x1 or 0x4 ("file format not recognized"); that failed `fixed_addr_coff_link.test` on the first attempt (`_workspaces/T528_r2_focus.log`). A probe of 0x1..0x80000 showed 0x2 / 0x8 / 0x20 / 0x40 / 0x2000 / 0x4000 / 0x8000 / 0x10000 / 0x20000 / 0x40000 / 0x80000 accepted; 0x2000 is a reserved bit with no PE/COFF meaning and no use in the repo.
- `compiler/obj/writer.ax`: sets the flag when `has_pinned_vma` (even for VMA 0).
- `compiler/link/linker.ax`: new `linker_section_from_coff_header` (pinned iff the flag is set, flag stripped from the merged section characteristics, VMA from `VirtualAddress`); all three COFF section-header loaders now use it (the two in-memory buffer loaders previously tested `VirtualAddress != 0`, the streaming file loader ignored pins). The ObjModel loader still uses `has_pinned_vma`, so both link paths follow the same rule and give the same image.

### Tests
- QA's three files are kept unchanged: `qa_pinned_vma_zero.test` + `qa_pinned_vma_zero_oracle.py` (now PASS), `qa_coff_4gib_not_truncated.test` (still XFAIL, pointing at T528a, ADR-0065 D3; not touched).
- New regression `pinned_zero_with_others.test` + `pinned_zero_with_others_oracle.py`: 3 objects: `.at.vec` pinned at 0 (8 bytes) + unpinned `.data`; `.at.text` pinned at 0x20; `.at.rom` pinned at 0x40 + unpinned `.text`. Checks, for the COFF path and the ObjModel path separately and against each other: pinned bytes at 0x00 / 0x20 / 0x40, `0x00` gap fill, unpinned sections placed after the pinned range (>= 0x42), each at a 16-byte boundary and exactly once, vector table not duplicated; plus objdump `-h` accepts obj1 and its raw header has `VirtualAddress 0` with the pin flag on `.at.vec` and no flag on `.data`. I did not build a mutant compiler for this new test; the equivalent defect is demonstrated by QA's `qa_pinned_vma_zero` FAIL before the fix and PASS after.

### Verification (snapshot `build-snap-T528`, fresh `taskctl.py snapshot T528` on HEAD f809491a, all source files byte-identical to the main tree)
- Build `python tools/build_axiomc.py --out build`, log `_workspaces/T528_r3_build.log`: stage1 (sources 96f5996e34585b11), seed A, stage2, stage3: `FIXED-POINT (O1) OK` sha256 1818f366b704b58b..., `STAGE0-GUARD OK`, `BUILD-AXIOMC OK`. (`_workspaces/T528_r2_build.log` is the superseded build with flag 0x10.)
- `tests/link/fixed_addr` + `tests/run/fixed_addr_oracle`, `--no-cache -j 2`, `_workspaces/T528_r3_focus.log`: `WEAK-NATIVE 0`, `TOTAL 22 PASS 21 FAIL 0 SKIP 0 XFAIL 1` (the XFAIL is `qa_coff_4gib_not_truncated.test`, T528a). All four oracle tests PASS on interp, native, native-O1.
- Regression scope (`link/ obj/ addr_native fixed_addr e13_1_unsafe_ffi_addr selfhost/link selfhost/obj selfhost/lir mir/unsafe freestanding`), run to completion on the final build, `_workspaces/T528_r3_suite.log`: `WEAK-NATIVE 0`, `TOTAL 372 PASS 367 FAIL 0 SKIP 4 XFAIL 1` (the 4 SKIPs are the `requires: axiom0-internal` tests; the 3 extra ids versus round 0 are the two QA ids and the new regression test, the XFAIL is the QA 4 GiB test).
- The QA task gate is run by the gate agent.

STATUS: COMPLETE round=1
