# T513 report — E13.3 freestanding startup, custom sections, CRT-free image emission

## Summary

`--profile freestanding|kernel` now produces PE32+ executables with no CRT, no `axiom_start`, no runtime stubs and no
`KERNEL32.dll` import table (the import directory is emitted only when the program itself declares an `@link` extern).
Implementation, bottom-up:

- `compiler/link/pe.ax`, `compiler/link/linker.ax`, `compiler/link/mod.ax`: `LinkerContext.entry_name` selects a new
  freestanding finalize path (`linker_finalize_freestanding_v2_to_buf`): the entry RVA is the `@entry` symbol (no
  `axiom_start`), no base `KERNEL32` imports, `.idata` only when an explicit `@link` import exists, custom sections
  follow the standard ones in sorted name order, and a `ud2` `axiom_panic` is defined only when something references it
  and the program does not define it (AXS-FRE-012 fallback). Public signatures are unchanged: `_ex` variants
  (`pe_link_multi_objs_and_libs_to_buf_ex`, `linker_emit_pe_image_ex`) carry the new parameters and the old names are
  wrappers (hand-written selfhost tests call the old ones).
- `compiler/target/x64/encode.ax`, `frame.ax`, `mod.ax`: frame kinds (normal / `@naked` / `extern "interrupt"` with or
  without CPU error code) stored in one extra word of the frame-metadata trailer of `X64FrameLayout.slot_offsets` (adding
  a struct field would have broken every test that builds the literal). `@naked`: no prologue, no epilogue, no `ret`,
  frame-slot accesses of the unreachable return block are dropped. Interrupt: push of all 15 GPRs, alignment pad when
  there is no error code, `rcx` = pointer to the hardware frame (`rsp+0x80`), `rdx` = error code (`[rsp+0x78]`) for the
  error-code form, restore, drop error code, `IRETQ`. `x64_emit_panic_handler_thunk` builds the 40-byte `PanicInfo`
  {message: str, file: str, line: u32, col: u32} and calls the user `@panic_handler`.
- `compiler/backend/session.ax`: `backend_emit_one_static_item_ex` routes a static into a custom COFF section
  (`.rdata`/`.data`/`.bss` otherwise, as T537); the old function is a wrapper.
- `compiler/driver/pipeline.ax`: finds `@entry`, `@panic_handler`, applies frame kinds (`@naked`, `extern "interrupt"`),
  routes `@section("...")` for `fn` and `static` items, honours `@no_mangle`, emits the panic-handler thunk and calls
  `pe_link_multi_objs_and_libs_to_buf_ex` with the entry symbol for freestanding/kernel profiles.
- `compiler/interp_opt/session.ax`: `--interp` runs the `@entry` function (preferred over `main`) and returns its value as
  the exit code.
- Tests (`tests/link/freestanding`): `run_entry_exit_code.ax`, `run_statics_sections.ax` (interp / native / native-O1
  with exit codes) and `freestanding_image.test` (oracle script + fixtures) that parses the produced PE and `objdump`
  output: zero DLL imports, entry RVA == `@entry` at `.text` start, `.boot` read-only / `.fwdata` read-write / `.fwtext`
  executable custom sections with the expected bytes, `@used` item retained, `.bss` zero-fill, naked function has no
  push/rbp/rsp/ret, interrupt handlers save every GPR and end with `iretq`, `ud2` trap when no handler (native exit
  status 0xC000001D vs interp 101), `@panic_handler` reached natively (explicit `@link("kernel32")` is the only import).

## Decisions

- Freestanding mode is passed to the linker as the entry symbol name (obj/link never see HIR/MIR, INV-LAYER-002).
- Frame kind lives in the metadata trailer rather than a new struct field (no ripple through test literals).
- The `PanicInfo` the thunk passes is the `@repr(C)` layout {str message; str file; u32 line; u32 col}; the thunk zeroes
  all fields (location tracking is not available at the trap site yet), so handlers can rely on the layout, not on contents.
- `extern "interrupt"` handlers preserve GPRs only (no XMM state); the architect's AXS-FRE-015 text mandates GPR
  preservation, XMM-using handlers must save them explicitly.

## Deviations / limits (not hidden)

- (Superseded by Round 1 / F1.) The PE image header keeps only the first 8 bytes of a section name (format limit);
  long names are kept in full in COFF objects and merged by full name in the linker.
- In `--interp`, a panic prints the message and exits 101 even when a user `@panic_handler` exists (native runs the
  handler); the trap fixture without handler matches natively/interp as "panic".
- `@global_allocator` dispatch hooks and the `AX_TYPE_INVALID_NAKED_FN` non-zero-frame backstop are not part of this
  change (typeck-side checks already exist from T512).
- `--emit=mc`/inspect paths in `compiler/backend/session.ax` do not apply frame kinds / section routing; only the real
  object/image paths in `compiler/driver/pipeline.ax` do.

## Test results (snapshot build-snap-T513, compiler built from snapshot sources)

- `link/freestanding` + `ui/freestanding`: 35 / 35 pass (7 link tests incl. the oracle, 28 ui).
- Smoke (`--smoke`): 59 / 59 pass.
- Affected groups (mc/frame, mc/isel, run/link_section_gc, link/, encode/, run/ffi, conformance/p13, selfhost link /
  encode / backend / driver, driver/dep_file): started at 13:50 with `-j 2 --no-cache`; still running after ~85 minutes
  (the selfhost groups rebuild the compiler per test), so no verdict is claimed for them here. The task gate and the
  periodic full run must cover them. Stage-1 (`axiom0 -> axiomc1`) compiles cleanly with the change.
- `grep -rn "native-after: T513" tests` prints nothing.

## Files changed

- compiler/backend/session.ax
- compiler/driver/pipeline.ax
- compiler/interp_opt/session.ax
- compiler/link/linker.ax
- compiler/link/mod.ax
- compiler/link/pe.ax
- compiler/obj/writer.ax
- compiler/target/x64/encode.ax
- compiler/target/x64/frame.ax
- compiler/target/x64/mod.ax
- tests/encode/axiom/gnu_as_vectors.ax
- tests/selfhost/link/qa_pe_headers_and_imports.ax.in
- tests/link/freestanding/run_entry_exit_code.ax
- tests/link/freestanding/run_statics_sections.ax
- tests/link/freestanding/freestanding_image.test
- tests/link/freestanding/freestanding_image_oracle.py
- tests/link/freestanding/fixtures/fs_min.ax
- tests/link/freestanding/fixtures/fs_full.ax
- tests/link/freestanding/fixtures/fs_hw.ax
- tests/link/freestanding/fixtures/fs_panic_trap.ax
- tests/link/freestanding/fixtures/fs_panic_handler.ax

## Round 1

QA gate (round 0) returned FAIL with three findings; all three are fixed.

- F1 (long `@section` names). `compiler/obj/writer.ax`: a section name longer than 8 bytes is written through the COFF
  string table (`/<decimal offset>` in the section header; the names follow the long symbol names in the string table, the
  string-table size word includes them; offsets above 9,999,999 make the writer fail instead of truncating).
  `compiler/link/pe.ax`: `MergedSection.long_name` keeps the full name; `linker_get_or_create_section_full` merges by the
  FULL name (two different long names are two sections even when their first 8 bytes agree; an exact <= 8 byte name never
  merges with a long-named one); the image header carries the first 8 bytes (duplicate 8-byte header names are legal in a
  PE image and `objdump -h` shows both sections). `compiler/link/linker.ax`: both COFF loaders pass the full name from the
  string table; custom sections with the same first 8 bytes sort by their full name, so the image does not depend on the
  object load order. Names starting with `.debug` and names containing `$` (grouped sections) keep the historical 8-byte
  merge. Design note: I first implemented a link diagnostic for colliding names, but QA's own `qa_adversarial` test links
  `.longsec1` and `.longsec2` successfully, and the task text allows either; distinct sections is the behaviour that keeps
  both QA tests valid without weakening either, and loses no data.
- F2: `tests/encode/axiom/gnu_as_vectors.ax` regenerated with `python tools/gen_encode_tests.py` (10211 vectors); no hand edit.
- F3: `tests/selfhost/link/qa_pe_headers_and_imports.ax.in`: `entry_name: 0 as *const u8,` added to the five `LinkerContext`
  literals; the generated bundle `qa_pe_headers_and_linker_diff.ax` is produced by the harness.

Verification (build-snap-T513 refreshed with `taskctl snapshot T513`, compiler built from the snapshot sources, `-j 2`,
`--no-cache`; progress lines were written to a scratch log):

- `link/freestanding` (task tests + QA tests, interp/native/native-O1 where applicable): 15 / 15 PASS, including
  `qa_long_section_names.test` (unchanged) and `qa_adversarial.test`.
- `encode/encode_tables_current.test`: PASS.
- `selfhost/link` (`qa_pe_headers_and_linker_diff` in interp / native / native-O1, `qa_pe_local_symbols`, bundles_current): 6 / 6 PASS.
- `--smoke`: 57 / 57 PASS (WEAK-NATIVE 3, same as round 0).
- A wider run (selfhost/obj_link_driver, selfhost/driver, run/link_section_gc, link/dll, link/gnu_ld, obj/) was still running
  after 30 minutes and was stopped by me; no verdict is claimed for it (the gate's affected set covers it).

### Files changed (round 1, on top of round 0)

- compiler/obj/writer.ax
- compiler/link/pe.ax
- compiler/link/linker.ax
- tests/encode/axiom/gnu_as_vectors.ax
- tests/selfhost/link/qa_pe_headers_and_imports.ax.in

## Round 2

Fix for QA finding F4 (`selfhost/obj/qa_obj_all.ax` FAIL in interp / native / native-O1).

- `tests/selfhost/obj/qa_coff_edge_cases.ax.in`, `test_name_length_boundaries`: the 9-byte section `.abcdefgh` now
  expects the header name `/30` (long symbol names occupy string-table offsets 4 and 14; the writer appends long
  section names after them) instead of the old 8-byte truncation; the string-table size is now `4 + 10 + 16 + 10 = 40`
  (was 30), checked against `compiler/obj/writer.ax` (`compute_strtab_size_with_sections`,
  `coff_put_section_name_ref`). New checks read the full name back from the string table at offset 30 (rc 18) and
  check that an exactly-8-byte name stays inline (rc 19).
- New `test_long_section_names` (rc 50-61): a 64-byte name (SPEC-52 maximum), `.shared_prefix_one` and
  `.shared_prefix_two` (same first 8 bytes), `.text` (short) and one long external symbol. It expects `/23`, `/88` and `/107`,
  header names that differ for the shared-prefix pair, `.text` inline, a string-table size of 126 that ends the
  file exactly, and every long name read back byte-for-byte (including NUL) from the string table. Helpers:
  `slash_offset` (parses `/<decimal>`), `strtab_name_eq`.
- Only the `.ax.in` source was edited. The bundle `qa_obj_all.ax` is regenerated by the harness (`gen_obj_tests.py`).

Verification. I ran `taskctl snapshot T513` (HEAD 5c62f0e + 33 changed files, bundles regenerated). Stage 2 was rebuilt
from the snapshot sources (`python tools/build_axiomc.py --out build --force`, exit 0, axiomc2 sha256 67a33a0f...).
Runs used `-j 2 --no-cache --exclude-requires axiom0-internal`. Logs and progress are in `_workspaces/artifacts/T513-r2-*.log`
and `T513-r2-progress.txt`.

- `obj/` (includes `selfhost/obj`): 7 results, 6 PASS, 0 FAIL, 1 SKIP (`obj/cdriver_coff.test`, axiom0-internal). This
  includes `selfhost/obj/qa_obj_all.ax` PASS in interp, native and native-O1, plus `selfhost/obj/bundles_current.test`.
- `link/` (includes `link/freestanding` with 15 results and `selfhost/link`): 40 results, 37 PASS, 0 FAIL, 3 SKIP (axiom0-internal).
- `--smoke`: 59 / 59 PASS.
- archcheck: 260 files scanned, 0 violations.
- `selfhost/fixedpoint` was not re-run because round 2 changed no compiler source. `e18_7_static_lib_conformance` was
  already failing before T513 (N1) and is not part of this round.

### Files changed (round 2)

- tests/selfhost/obj/qa_coff_edge_cases.ax.in
- _workspaces/reports/T513-report.md

STATUS: COMPLETE round=2
