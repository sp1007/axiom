# T528a report

## Summary
Unhosted (`freestanding` / `kernel`) builds now place constant `@at` / `@addr` items (SPEC-55, ADR-0065 D1-D4):

- Driver (`compiler/driver/pipeline.ax`): a placed `fn` goes into its own pinned section `.at.text.<name>`; an
  initialised `static` into `.at.rdata.<sym>` / `.at.data.<sym>`; overlays (`static` without initialiser, bodyless `fn`)
  become absolute symbols with the declared size and no bytes. One object model is used when fixed items exist (no
  per-module objects). The low-memory per-module path already declines unhosted builds and now also declines `--format bin`.
- `--format bin|pe` (`opts.ax`): `bin` links the object model (plus extra `.obj` files) with the raw image writer;
  rejected with `AX_DRIVER_FORMAT_UNSUPPORTED` (348) in other profiles, for non-executables, with `--emit`, with
  libraries, and by commands other than `build`.
- PE (`compiler/link`): a pinned section gets RVA `A - ImageBase`; pins sharing a page are merged into one section with
  zero fill; unpinned sections are placed around them; a header covers the hole after it so the image stays loadable.
  Unrepresentable pins give `AX_LINK_AT_UNPLACEABLE` (347), with `symbol`, `address`, `image_base`.
- A freestanding exe with fixed items hands its object model to the multi-input link (ADR-0065 D5), so 64-bit pins survive
  with or without extra `.obj` / library inputs.
- COFF writer refuses pinned VMAs and absolute values of 4 GiB or more; the driver reports 347 first.
- Linker: absolute symbols carry their declared size and are checked against pinned sections (D4); the streaming
  relocation path handles absolute symbols; absolute REL32 is range checked; raw images keep 64-bit addresses.
- `lir/builder.ax`: in unhosted profiles a call to, or value of, a bodyless `@at` fn uses the constant address
  (indirect call), since an absolute target may be outside rel32 range.
- `AX_LINK_AT_OVERLAP` moved from 141 to 349 and is registered in `compiler/diag/code.ax`: 141 is the driver's
  `AX_FFI_GENERIC_EXPORT`, so T528's linker overlap used to render under that name.

Decisions and limitations:
- Overlay-over-placement at the same address is still reported by sema (`AX_UNSAFE_MISALIGNED_AT`, reason `overlap`);
  an overlay inside a placed function body is reported by the linker (`AX_LINK_AT_OVERLAP`).
- A block-scope `@at(E) static x = init` stays a runtime store (not an item); `@thread_local` with `@at` is not placed.

## Files changed
- compiler/diag/code.ax
- compiler/driver/opts.ax
- compiler/driver/pipeline.ax
- compiler/lir/builder.ax
- compiler/link/pe.ax
- compiler/link/linker.ax
- compiler/link/mod.ax
- compiler/obj/writer.ax
- tests/link/fixed_addr/qa_coff_4gib_not_truncated.test
- tests/link/fixed_addr/qa_pinned_vma_zero_oracle.py
- tests/link/fixed_addr_image/fixed_addr_image.test
- tests/link/fixed_addr_image/fixed_addr_image_oracle.py
- tests/link/fixed_addr_image/fixtures/image.ax
- tests/link/fixed_addr_image/fixtures/overlay_in_fn.ax
- tests/link/fixed_addr_image/fixtures/overlay_on_static.ax
- tests/link/fixed_addr_image/fixtures/pe_high.ax
- tests/link/fixed_addr_image/fixtures/qa_low_addr_fn.ax
- tests/link/fixed_addr_image/fixtures/qa_mm_hw.ax
- tests/link/fixed_addr_image/fixtures/qa_mm_main.ax
- tests/link/fixed_addr_image/fixtures/qa_order.ax
- tests/link/fixed_addr_image/fixtures/ux.ax
- tests/link/fixed_addr_image/fixtures/ux_dup.ax
- tests/link/fixed_addr_image/qa_image_adversarial_oracle.py
- tests/link/fixed_addr_image/qa_image_high_addr_containers.test
- tests/link/fixed_addr_image/qa_image_low_addr_fn.test
- tests/link/fixed_addr_image/qa_image_many_pins.test
- tests/link/fixed_addr_image/qa_image_mixed_sections.test
- tests/link/fixed_addr_image/qa_image_order.test
- tests/link/fixed_addr_image/qa_image_named_overlay.test
- _workspaces/reports/T528a-report.md

## Tests
Run in `build-snap-T528a` (compiler `build/axiomc2.exe`).
- `python tools/build_axiomc.py --out build`: rc=0 (stage 1-3, stage-0 guard byte-identical on 6 smoke programs).
- `tests/link/fixed_addr_image/fixed_addr_image_oracle.py`: FIXED-ADDR-IMAGE ok (includes running the pinned PE, exit 97).
- First affected-suite run (`tools/axtest.py -j 2 --no-cache`: link/ obj/ fixed_addr e13_1_unsafe_ffi_addr addr_native
  selfhost/link selfhost/obj selfhost/lir selfhost/driver mir/unsafe freestanding diag driver/): TOTAL 522, PASS 510,
  FAIL 7, SKIP 5. The seven failures were mine: `link/dll/pe_dll`, `link/dll/qa_dll_boundary` and
  `ui/freestanding/naked_and_section_invalid` (diagnostic code 141 collision), and four new fixture sources discovered
  as tests (now under `tests/link/fixed_addr_image/fixtures/`).
- After the fixes and a rebuild (`build_axiomc.py` rc=0), rerun with `-j 2 --no-cache`: link/ obj/ fixed_addr
  ui/freestanding unit/diag addr_native e13_1_unsafe_ffi_addr: TOTAL 286, PASS 281, FAIL 0, SKIP 5. This covers the
  seven earlier failures, `tests/run/fixed_addr_oracle` and `tests/run/unsafe/addr_native`.
- The long selfhost driver / object-link / lowering bundles passed in the first run and were not repeated: the later
  compiler change is only the value of one diagnostic code.

## Spec deviations
- A bodyless `@at` / `@addr` `fn` (SPEC-55 function overlay) cannot be written in the Axiom compiler's front end today
  (item-level `extern` needs a body; `@at` inside `extern "C" { }` reports `AX_ADDR_BAD_ARGS`). The backend support for it
  (absolute symbol, constant-address call) is in place but not exercised by a test.

## Follow-ups
- Front end (parser / HIR lowering): accept bodyless placed `extern` functions in unhosted profiles, then add a test.

## Round 1
- F1: the PE layout now starts the first section after the real `SizeOfHeaders` and limits the table to 96 sections; pins
  that cannot fit give `AX_LINK_AT_UNPLACEABLE`; a one-byte `.axpad` section fills a hole right after the headers.
  The task oracle links 90..97 pinned ranges (both sides of the limit) and all-pinned images, and runs them.
- F3: ADR-0065 D5 implemented; the oracle covers extra `.obj`, `.lib`, duplicate symbol and `--format bin`.
- F2: not fixed here (task T528b); `qa_image_low_addr_fn.test` is marked `xfail: T528b`.

### Round 1 tests
- `build_axiomc.py --out build` in the refreshed snapshot: rc=0.
- `tools/taskgate.py --task T528a -j 2`: 594 ids, TOTAL 930, PASS 928, FAIL 1, SKIP 0, XFAIL 1 (the F2 test, T528b);
  archcheck clean, memgate PASS. The one failure, `driver/dep_file/qa_cache_e2e_rtread`, hit the 10 s default command
  timeout while other agents were loading the machine; rerun alone it passes (2.6 s). The gate's exit code was 1.

## Round 2 (F1, the layout of a PE image with pins)
Root cause: `lnk_check_pinned_section_table` decided "is a pad needed", "where is the first section" and "is the pin there"
for different section counts, and nothing checked the result. The layout is now one plan, and the written header is checked.

Invariant (stated in `linker_layout_pinned_for_pe`), for the FINAL section table:
1. 1 <= NumberOfSections <= 65535; SizeOfHeaders is file aligned and covers the table;
2. the first section starts exactly at SizeOfHeaders rounded up to a page;
3. each section has a non-zero VirtualSize and starts where the previous one ends;
4. SizeOfImage is the end of the last section and at most 0x77000000.

- Layout: after the pins are grouped, `lnk_place_unpinned` puts each other section at the lowest free pages (first fit). A hole
  after the headers is closed by `.axpad`, or, when a longer table or the pin leaves no room for it, by a larger SizeOfHeaders
  (the F1 case: 92 pins from RVA 0x2000 now has SizeOfHeaders 0x1200 and runs). So pins are rejected only when the lowest one
  is covered by the smallest table, or the image would pass the size limit.
- Guard: `lnk_loader_accepts` re-reads the finished header bytes and checks 1-4, and each pin is compared with `A - ImageBase`,
  before the first byte is written. A violation is `AX_LINK_AT_UNPLACEABLE`, rc=1.
- Section count: the old limit of 96 rejected images that load. Measured on hand-made PEs: 97, 197, 1000 and 65535 sections load
  on this Windows 11. 96 is the documented Windows XP-era limit; our images require subsystem version 6.0. The limit is now the
  16-bit field. Not measured on Windows versions other than this one.
- Upper address limit (QA's 1.87 GiB note): the loader refuses SizeOfImage above 0x77000000, whatever the section kind. Measured
  on hand-made PEs: 0x77000000 loads, 0x77001000 gives ERROR_BAD_EXE_FORMAT, for read-only, writable and code sections. It is a
  sound limit, so it is enforced for images with pins.
- DLL: images are `DYNAMIC_BASE`, so no address in them is fixed. A pin in a DLL link is now always `AX_LINK_AT_UNPLACEABLE`; the
  DLL writer had no support for the holes that pins leave. (From the CLI such pins were already refused, by the COFF limit.)

Limits that remain:
- First fit is not an optimal packing. A pinned image whose unpinned sections nearly fill every hole below 0x77000000 could be
  rejected although another order fits.
- With `--hardened` each function has a 16-byte CFI prefix before its address, so a function pinned at RVA 0x1000 needs 0xFF0 and
  is rejected, and functions pinned back to back overlap. Both are real conflicts.
- If the write-time guard ever fired, an empty output file would remain next to rc=1.

### Round 2 tests
- `fixed_addr_image_oracle.py`: `section_table` is rewritten as a sweep of 3 program variants x 11 pin counts x 5 first RVAs, around
  94/95 and 196/197 sections. An accepted image must have each pin in place, meet the invariant and run with the right exit code; a
  link must be rejected exactly when `first pin < first RVA for that section count`. `loader_probe` checks those limits on
  hand-made PEs that do not come from our linker. The sweep requires both ways of closing the hole to occur.
- Liveness: an earlier form of the sweep, run on the round 1 compiler, failed on QA's repro (92 pins from RVA 0x2000 does not load).
  A mutant compiler without the larger SizeOfHeaders gives `AX_LINK_AT_UNPLACEABLE` from the write-time guard for 92 pins from
  0x2000 and 194 from 0x3000 (rc=1), and the sweep fails on it.
- Random layouts (scratch script, not committed; mixed fn/static/zero data, shared pages, far pins, `-O1`, `--hardened`,
  `--low-memory`): 160 programs, 140 accepted and run, 20 rejected, all as the model predicts. An earlier run of 60 had mismatches
  only with `--hardened`; the model did not know the CFI prefix.
- `qa_image_many_pins` and `qa_image_order` pass unchanged; `qa_image_low_addr_fn` stays `xfail: T528b`.
- Build: stage 1 used the reduced bundle, no fallback WARNING; stage 2 and 3 have the same hash; stage-0 guard OK.
- `tools/taskgate.py --task T528a -j 2` in the refreshed snapshot (HEAD 2ef03577): exit 0, 595 ids,
  TOTAL 931 PASS 913 FAIL 0 SKIP 17 XFAIL 1 (XFAIL is the T528b test); no rerun was needed.

### Follow-ups (outside this task)
- ADR-0065 D2 text: add the 0x77000000 limit, the padded SizeOfHeaders and the DLL rule.
- Images WITHOUT pins: `linker_assign_rvas` always starts at RVA 0x1000 and `LNK_IMAGE_SIZE_LIMIT` is 0x80000000. By the rules
  measured here, 95 or more sections, or an image above 0x77000000, would link and not load. Found by reading, not reproduced.

## Unblock round
ADR-0065 D7/D8, the three items of "Remaining work". Only `compiler/driver/pipeline.ax`, `compiler/obj/writer.ax` and tests changed.

- F5 and the overlay half of F4: `PipelineCtx.coff_container` (set when the artifact is not an executable);
  `pipe_emit_fixed_overlay` leaves out the symbol of an overlay of 4 GiB or more unless something already names it.
- F4: `pipe_model_to_coff` is the only caller of `coff_write_to_buf` in `compiler/driver` (checked with grep: the import and
  one call). It runs `linker_check_coff_representable`, and reports `AX_LINK_IMAGE_TOO_LARGE` when the writer refuses, so false
  always has a diagnostic. All paths of the caller table use it. The unused import `coff_write_path_bytes` is removed.
- `coff_write_path_bytes` returns false before it opens the file when the writer refuses.
- The message text is a byte array, as elsewhere in the driver: axiom0 rejects `.ptr` / `.len` on a `str`.

Tests added:
- `fixed_addr_image_oracle.py`, `containers`, for `freestanding` and `kernel`: high overlay as `--kind lib` (one and two user
  modules), `--kind obj`, `--emit obj`, `--kind dll`, with no `REG` symbol in the objects; an overlay at `0xFFFF_FFFC` keeps its
  absolute symbol; a DLL over a library with an overlay at `0x7_0000_0000` reads the mapped value; a placed `fn` and `static`
  at 4 GiB or more give `AX_LINK_AT_UNPLACEABLE` and no output in the same four kinds. Liveness: with the compiler of the
  previous round these cases give 16 failures.
- `qa_pinned_vma_zero_oracle.py`, mode `4gib`: `coff_write_path_bytes` returns false and creates no file.

Caller-table paths with no failure test, because small input cannot provoke a failure there: `inspect --emit=obj` (ignores
`@at` placement), the `--low-memory` per-module object (hosted only, no pins), multi-module objects (not used with fixed
items), the COFF copy of a hosted multi-input link (no pins), and the `AX_LINK_IMAGE_TOO_LARGE` text (needs more than 65279
sections, 4 GiB or 10 MB of names). The DLL copy is covered by the placed items.

Results in `build-snap-T528a` (HEAD b03e87d plus this task):
- `build_axiomc.py --out build`: stage 2 == stage 3 (sha256 816106b8e61f68ae), stage-0 guard OK, no T794 fallback WARNING.
  A first attempt did warn: it was a compile error in the new helper (the `str` fields above), fixed before this build.
- Byte identity without fixed-address items, against the compiler of HEAD (cached seed of the base commit): 88 builds
  (36 exe, 31 obj, 14 lib, 7 dll; `tests/run/basic`, `tests/modules`, freestanding fixtures, `--low-memory`, `-O1`), all with
  output, 0 differ.
- `tools/taskgate.py --task T528a -j 2 --compiler build/axiomc2.exe`: exit 0, 599 ids, TOTAL 937 PASS 936 FAIL 0 SKIP 0
  XFAIL 1 (`qa_image_low_addr_fn`, T528b); archcheck 0 violations; memgate PASS. No rerun was needed.
  `qa_image_high_addr_containers` is part of the gate and passes unchanged.

## Fix round 1
QA's "Gate after unblock" (F6, F7) and the hosted-profile DLL.

- F6, `compiler/link/linker.ax`: `lnk_needs_base_reloc` (an `ADDR64` whose target is not an absolute symbol) is used by both
  the count and the fill loop of `pe_populate_reloc_section`, the only place that emits or sizes `.reloc`; it serves both DLL
  writers. With no entry left the existing 12-byte dummy block is written. The mark `is_absolute` of symbols merged from COFF
  inputs is kept by all loaders, so two extra objects (one `.set K`, one using it) are covered too.
- F7: the COFF copy leaves out the overlays of 4 GiB or more (D8), so the DLL link now also gets the overlays as an object
  model (`overlays` parameter of `pe_link_dll_multi_objs_and_libs_to_buf_hardened`, loaded before archive members are
  chosen), and `lnk_reject_wide_abs` gives `AX_LINK_AT_UNPLACEABLE` with symbol and address when a relocation names one.
  `--kind lib` does not link, so each extra object is checked with `linker_check_obj_names_wide_abs` (only when a wide
  overlay exists). A symbol that nothing defines keeps `AX_LINK_UNDEFINED_SYMBOL`.
- Hosted DLL with a placed item: it built, and the item was not at its address. `__ax_init_placed_fn_slots` runs only from
  `main` / the entry, which a DLL does not have: a static `= 55u32` at `0x20000000` read 0 from the loaded DLL, and for a
  placed `fn` at `0x21000000` the DLL returned the address while `VirtualQuery` showed the page free. Both are now
  `AX_LINK_AT_UNPLACEABLE` (`pipe_reject_hosted_dll_placements`; also with `--low-memory`, `--jobs 4`, `-O1`). Hosted
  executables are unchanged. REL32 to a small absolute address in a DLL is out of range, so it cannot be silently wrong.

Tests: `fixed_addr_image_oracle.py`, `named_inputs`. The DLLs are loaded with the preferred base taken, and the value is
compared: overlay named by an extra object, absolute symbol of a second extra object, an `ADDR64` to the object's own data
(still rebased) beside an absolute one, F7 for dll and lib, an undefined symbol, hosted DLL with a placed static and fn. The
round 0 compiler fails 7 of these checks. `qa_image_named_overlay.test` passes unchanged.

Seen, not in this round: the text form of 347 names neither symbol nor address, and JSON cuts the address to 32 bits (T528f).

Results in `build-snap-T528a` (HEAD fe1a68c plus this task):
- `build_axiomc.py --out build`: stage 2 == stage 3 (sha256 8caf20aebb4feb45), stage-0 guard OK, no T794 fallback WARNING.
- Byte identity with the compiler of the base commit: the 88 builds of the unblock round and 4 more with a GNU `as` extra
  object (dll, freestanding dll, lib, exe): 0 differ.
- `tools/taskgate.py --task T528a -j 2 --compiler build/axiomc2.exe`: exit 0, 600 ids, TOTAL 938 PASS 937 FAIL 0 SKIP 0
  XFAIL 1 (`qa_image_low_addr_fn`, T528b); Failing ids: none; archcheck 0 violations; memgate PASS. No rerun was needed.
  `selfhost/fixedpoint/fixedpoint.test` did not show up as a failure.
- A first build attempt was stopped by a 30-minute `timeout` that I had set (rc=143 in the seeded stage, under load); the
  rerun without it completed. Not a compiler failure.

STATUS: COMPLETE round=1
