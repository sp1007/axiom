# T528a QA

## Round 0

Snapshot `build-snap-T528a` (HEAD d3ad6179 + change set, byte-identical to the main tree);
`python tools/build_axiomc.py --out build` reuses all stages (compiler matches the sources, sha256 f6e002753542...).
`taskctl changes T528a`: 15 files + report, no REFUSED line.

### Findings

- Note (follow-up, architect): `spec/diagnostics.md` has a row for `AX_LINK_AT_OVERLAP` only; `AX_LINK_AT_UNPLACEABLE`
  (SPEC-55 AXS-ADR-050) and `AX_DRIVER_FORMAT_UNSUPPORTED` (in no spec) are missing. The file is outside the task paths.
- **F1 (FAIL, confirmed)** `compiler/link/linker.ax` `linker_layout_pinned_for_pe` / `linker_assign_rvas_pinned`
  (first RVA is fixed at SectionAlignment, no section-count or header-size check). A freestanding PE with many pinned
  page ranges links with rc=0 and no diagnostic, but Windows cannot load it. Repro: N placed `unsafe fn` at
  `0x1_4100_0000 + i*0x10000` plus an `@entry` that calls them; `axiomc build p.ax -o p.exe --profile freestanding`.
  N=91 (93 sections, SizeOfHeaders 4096) runs; N=93, 94, 95, 96, 120 (SizeOfHeaders 4608 > first section RVA 0x1000,
  and above 96 sections) give "Exec format error". Expected (ADR-0065 D2, "the ordered section table can hold it ...
  Otherwise the link fails"): `AX_LINK_AT_UNPLACEABLE`, or a loadable image. `--format bin` of the same source works.
- **F2 (FAIL, confirmed; root cause pre-existing at HEAD, outside the task paths)** A placed `fn` whose address decodes
  as an intrinsic code is silently not emitted: `compiler/mir/builder.ax:3685` `mb_is_intrinsic_fn` treats any
  attribute with a single integer argument (here `@at(N)`) as an intrinsic marker. Dropped: N = 0x100, 0x800, 0x1000,
  0x1001, 0x1008, 0x1100, 0x1800, 0x2000, 0x2100, 0x3000, 0x3100 (deterministic); kept: 0x10, 0xff0, 0x3ff0, 0x4000,
  0x8000. Repro: `@at(0x1000) pub unsafe fn reset_handler() -> u32 { 40u32 }` plus `@entry fn _start() -> i32 { 3i32 }`;
  `axiomc build isr.ax -o isr.bin --profile freestanding --format bin` gives rc=0, 88 bytes and no handler (the same
  source with 0x0800_1000 gives 168 bytes). A direct call gives `AX_LINK_UNDEFINED_SYMBOL: a` instead. This breaks the
  task goal ("every item at its declared address in the final image"); an unreferenced handler or ISR is lost without
  any diagnostic. The HEAD compilers of build-snap-T794 / T558b also emit no body. Fix needs `compiler/mir/builder.ax`
  (lock it for this task, or file a priority fix task).
- **F3 (FAIL unless the architect accepts it)** `compiler/driver/pipeline.ax` (freestanding exe branch): with any extra
  `.obj` or library input the link goes through COFF, so every pin of 4 GiB or more is refused. The default ImageBase
  is 0x1_4000_0000, so all PE-representable pins are above 4 GiB: a freestanding PE with an extra object and any pin
  cannot be built. Repro: `axiomc build ux.ax helper.obj -o ux.exe --profile freestanding` with
  `@at(0x1_4100_0000) unsafe static mut V: u32 = 4u32;` gives `AX_LINK_AT_UNPLACEABLE` (`--format bin` works).
  ADR-0065 D2 requires exact placement when representable; D3 keeps 64-bit values for in-memory model links. The error
  is loud, not a miscompile.
- Notes (no FAIL): `AX_LINK_AT_OVERLAP` from the linker has no `data.symbol_a/symbol_b/address` (SPEC-55 AXS-ADR-023;
  the D4 path added here follows T528's section path) and prints the code name twice. A group of pins sharing a page
  ORs section flags (code + `static mut` gives a writable and executable section). `--format` is not in the usage text.
  `--emit obj` writes relocation offsets without adding the pinned section `VirtualAddress` (T528 writer layout;
  external COFF tools misread them). Raw images are limited to 256 MiB span (T528), so flash at 0x0800_0000 with an
  initialised static in RAM at 0x2000_0000 cannot be written.

### Acceptance checks (my own runs, snapshot compiler)

- `--emit obj` of `fixtures/image.ax`: `objdump -h -t` shows `.at.text.reset_handler` 0x08001000,
  `.at.text.nmi_handler` 0x08001100, `.at.rdata.*VECTORS` 0x08000000, `.at.data.*COUNTER` 0x08002000; `UART_DATA` is
  `(sec -1)` value 0x40001000; placed symbols are defined only in pinned sections.
- `--format bin`: 8916 bytes, vectors 0x8001000 / 0x8001100, 55 at offset 0x2000, zero gap 16..0x1000.
- PE: `.at.*` at 0x141000000 / 0x142000000 / 0x143000000, exit 97. Pin below ImageBase and COFF >= 4 GiB give 347;
  hosted `--format bin` gives 348.
- Out-of-order + adjacent pins (PE exit 401, raw bytes right), two user modules, `--low-memory`, `--jobs 4`,
  `--hardened`, `-O1` agree. Overlap fn/fn gives AT_OVERLAP, static/static gives the sema overlap diagnostic.
- Codes 347/348/349 are unique in `compiler/diag/code.ax` and unused in the other live snapshots.
- Native evidence: the task oracle compares the PE exit code; mutating `40u32` to `41u32` in a copy of
  `pe_high.ax` gives `FAIL: pinned PE exit code 97 98`.

### Gate run

`TOTAL 931 PASS 914 FAIL 0 SKIP 17 XFAIL 0`, taskgate exit 0, MEMGATE PASS; it includes the selfhost driver and
lowering bundles the engineer did not repeat. The four QA tests below were added afterwards and run separately on the
refreshed snapshot: `axtest -j 2 --no-cache tests/link/fixed_addr_image` gives TOTAL 4 PASS 2 FAIL 2 (the failures are
`qa_image_many_pins` = F1 and `qa_image_low_addr_fn` = F2). `archcheck`: 279 files, 0 violations. `taskctl changes`
after adding the QA files: no REFUSED line.

### taskgate T528a (`tools/taskgate.py`)

- root `D:/projects/compiler/new lang/build-snap-T528a`, HEAD `d3ad617993fa`, compiler `D:/projects/compiler/new lang/build-snap-T528a/build/axiomc2.exe`, `-j 2` (explicit upper bound)
- memory budget 5.0 GB (0.8 x 6.3 GB available at start); peak reserved 2.3 GB, max 2 tests in flight, 0 oversize test(s) ran alone
- change set: 16 file(s) (working tree of build-snap-T528a vs HEAD)
  - `_workspaces/reports/T528a-report.md`
  - `compiler/diag/code.ax`
  - `compiler/driver/opts.ax`
  - `compiler/driver/pipeline.ax`
  - `compiler/link/linker.ax`
  - `compiler/link/mod.ax`
  - `compiler/link/pe.ax`
  - `compiler/lir/builder.ax`
  - `compiler/obj/writer.ax`
  - `tests/link/fixed_addr/qa_coff_4gib_not_truncated.test`
  - `tests/link/fixed_addr_image/fixed_addr_image.test`
  - `tests/link/fixed_addr_image/fixed_addr_image_oracle.py`
  - `tests/link/fixed_addr_image/fixtures/image.ax`
  - `tests/link/fixed_addr_image/fixtures/overlay_in_fn.ax`
  - `tests/link/fixed_addr_image/fixtures/overlay_on_static.ax`
  - `tests/link/fixed_addr_image/fixtures/pe_high.ax`
- planned: 593 ids (own 8, affected 563, smoke 38; deduplicated), 45 under selfhost/; ETA <= 1h02m at -j 2
- wall time: 4112.7 s (axtest 3960.1 s)

| part | ids | results | PASS | FAIL | SKIP | XFAIL | CACHED |
|---|---|---|---|---|---|---|---|
| own | 8 | 12 | 12 | 0 | 0 | 0 | 0 |
| affected | 563 | 882 | 865 | 0 | 17 | 0 | 5 |
| smoke | 38 | 59 | 59 | 0 | 0 | 0 | 0 |
| **total (dedup)** | 593 | 931 | 914 | 0 | 17 | 0 | 5 |

Skipped (17):
- requires axiom0-internal (excluded for this compiler): `link/link.test` [], `link/local_symbols/local_symbols.test` [], `link/local_symbols/qa_static_not_global.test` [], `mc/frame/cdriver_probe.test` [], `mc/frame/cdriver_probe_edge.test` [], `mc/frame/cdriver_verify_align.test` [], `mc/frame/cdriver_verify_framesize.test` [], `mc/frame/cdriver_verify_operand.test` [], `mc/frame/cdriver_verify_regclass.test` [], `mc/frame/cdriver_verify_shadow.test` [], `mc/isel/cdriver_abi.test` [], `mc/isel/cdriver_abi_edge.test` [], `mc/isel/cdriver_abi_qa.test` [], `mc/isel/cdriver_abi_qa2.test` [], `obj/cdriver_coff.test` [], `selfhost/drop/drop_oracle.test` [], `unit/diag/diag_unit.test` []

Counts per group:

| group | ids | failing | parts |
|---|---|---|---|
| abi | 1 | 0 | smoke |
| build_native | 1 | 0 | smoke |
| conformance | 45 | 0 | affected, smoke |
| diff | 2 | 0 | smoke |
| driver | 39 | 0 | affected, smoke |
| encode | 1 | 0 | smoke |
| examples | 1 | 0 | smoke |
| ffi | 1 | 0 | smoke |
| fmt | 1 | 0 | smoke |
| fuzz | 1 | 0 | smoke |
| hir | 1 | 0 | smoke |
| inspect | 1 | 0 | affected, smoke |
| lex | 1 | 0 | smoke |
| link | 60 | 0 | affected, own, smoke |
| link2 | 2 | 0 | affected, smoke |
| lir | 78 | 0 | affected, smoke |
| mc | 47 | 0 | affected, smoke |
| mir | 1 | 0 | smoke |
| modules | 38 | 0 | affected, smoke |
| obj | 3 | 0 | affected, smoke |
| opt | 1 | 0 | smoke |
| opt2 | 1 | 0 | smoke |
| parse | 1 | 0 | smoke |
| perf | 1 | 0 | smoke |
| programs | 1 | 0 | smoke |
| resolve | 1 | 0 | smoke |
| run | 159 | 0 | affected, smoke |
| selfhost | 45 | 0 | affected, smoke |
| std | 1 | 0 | smoke |
| tools | 1 | 0 | smoke |
| typeck | 1 | 0 | smoke |
| ui | 51 | 0 | affected, smoke |
| unit | 2 | 0 | affected, smoke |
| verify | 1 | 0 | smoke |

Affected-set derivation: `tools/affected_map.txt` rows for the touched modules (`compiler/lir` 227 ids,
`compiler/driver` 81, `compiler/link` 80, `compiler/diag` 10) plus changed test files; full list in
`build-snap-T528a/_workspaces/artifacts/taskgate-T528a.log`.

- no-op (select nothing): `_workspaces/reports/T528a-report.md`
- unmatched changed files: none
- deferred to the periodic full run (39 ids, list in JSON `affected.deferred`): `selfhost/abi/qa_abi_classify_and_seam.ax`, `selfhost/abi/qa_abi_lir_lower.ax`, `selfhost/ast/qa_ast_all.ax`, `selfhost/backend/qa_backend_interp.ax`, `selfhost/backend/qa_backend_native.ax`, `selfhost/cap/qa_own_cap.ax`, `selfhost/drop/qa_drop_all.ax`, `selfhost/encode/qa_encode_relocs_and_frames.ax`, `selfhost/hir/qa_hir_all.ax`, `selfhost/interp/qa_interp_all.ax`, `selfhost/interp_opt/qa_interp_opt_interp.ax`, `selfhost/interp_opt/qa_interp_opt_native.ax`, `selfhost/isel/qa_isel_all.ax`, `selfhost/kernel_source_diag/qa_kernel_source_diag_all.ax`, `selfhost/lex/qa_lex_all.ax`, `selfhost/lex/u64_max_literal.ax`, `selfhost/lexer/qa_lexer_all.ax`, `selfhost/mir/qa_mir_builder_and_drop.ax`, `selfhost/mir/qa_mir_text_roundtrip.ax`, `selfhost/obj_link_driver/qa_obj_link_driver_diff.ax` ...

Smoke: seed=285368514, always `run/str/hello.ax`, `ui/typeck/type_unknown.ax`, `diff/002-arithmetic.ax`; picks abi=`abi/win64_float/native_abi_calls.test`, build=`build/low_memory/low_memory_per_module.test`, build_native=`build_native/qa_assert_and_backedge_fixups.ax`, conformance=`conformance/p7/0017_generic_001_identity.ax`, diff=`diff/opt/const_fold.ax`, driver=`driver/version.test`, encode=`encode/atomics/encode_atomics.ax`, examples=`examples/grep.test`, ffi=`ffi/win64_abi_oracle/win64_layout_offsetof.test`, fmt=`fmt/if_comptime/if_comptime.test`, fuzz=`fuzz/qa_seed_test.ax`, hir=`hir/basic.ax`, inspect=`inspect/async_layout.test`, lex=`lex/L02_tuple_index.ax`, link=`link/objdump_validate.test`, link2=`link2/multi_mod_pkg`, lir=`lir/div.test`, mc=`mc/regalloc/fixed_regs_o2.ax`, mir=`mir/build/bitnot.ax`, modules=`modules/std_root.test`, obj=`obj/determinism/string_symbols.test`, opt=`opt/qa_dce_run.ax`, opt2=`opt2/inline_scc_and_attributes.ax`, parse=`parse/async/async_fn_and_await.ax`, perf=`perf/loop.ax`, programs=`programs/word_count.ax`, resolve=`resolve/simple.ax`, run=`run/numeric/qa_div_zero.ax`, selfhost=`selfhost/intrinsics/qa_unreachable_abort.ax`, std=`std/core/qa_driver_std_discovery.ax`, tools=`tools/build_axiomc_fallback/stage1_failure_is_not_a_seed_failure.test`, typeck=`typeck/async/await_outside_async_neg.ax`, ui=`ui/cfg/labeled_loop_err.ax`, unit=`unit/kernel/hash_vectors_current.test`, verify=`verify/drop/cond_drop_flag_ok.test`

Cache: CACHED 5, miss 213, uncacheable 357, stored 176, dep_source exact, verification sample seed=1354053174 n=20 of 23 hits, mismatch none, rejected {}, producer snapshot
WEAK-NATIVE: 1 in the run; 0 in the task's own/changed tests
Baseline (`D:\projects\compiler\new lang\build-snap-T528a\_workspaces\baseline-failures.txt`): BASELINE OK
Failing ids: none
archcheck: clean (exit 0) archcheck: 279 files scanned, 0 violations
smoke-check (tests/smoke.list): OK; est. worst-case draw 176 s
memgate: PASS (exit 0, 27.2 s, milestone M2)

### memgate (`tools/memgate.py`, corpus small, milestone M2)

| workload | arenas MiB (vs baseline) | heap_peak MiB | rss MB (vs baseline) | cap | status |
|---|---|---|---|---|---|
| b1_hello_O0 | 0.13 (+0.3 %) | 0.85 (+0.1 %) | 11.3 (-1.7 %) | rss_mb<=32 | PASS |
| b1_hello_O1 | 0.13 (+0.3 %) | 0.85 (+0.0 %) | 11.5 (-1.7 %) | rss_mb<=32 | PASS |
| b2_json_fmt_O1 | 13.02 (+0.1 %) | 24.58 (+0.1 %) | 38.6 (+0.0 %) | rss_mb<=64 | PASS |
| b3_intrinsic_ops_O1 | 17.60 (+0.0 %) | 45.74 (+0.0 %) | 59.0 (+0.0 %) | rss_mb<=128 | PASS |
| b4_gen_large_O1 | 8.25 (+0.5 %) | 26.94 (+0.0 %) | 60.5 (+0.3 %) | rss_mb<=192 | PASS |

MEMGATE PASS (5 workload(s))

## Files changed
- tests/link/fixed_addr_image/qa_image_adversarial_oracle.py
- tests/link/fixed_addr_image/qa_image_order.test
- tests/link/fixed_addr_image/qa_image_many_pins.test
- tests/link/fixed_addr_image/qa_image_low_addr_fn.test
- tests/link/fixed_addr_image/qa_image_mixed_sections.test
- tests/link/fixed_addr_image/qa_image_high_addr_containers.test
- tests/link/fixed_addr_image/qa_image_named_overlay.test
- tests/link/fixed_addr_image/qa_image_archive_overlay.test
- tests/link/fixed_addr_image/fixtures/qa_order.ax
- tests/link/fixed_addr_image/fixtures/qa_mm_main.ax
- tests/link/fixed_addr_image/fixtures/qa_mm_hw.ax
- tests/link/fixed_addr_image/fixtures/qa_low_addr_fn.ax
- _workspaces/reports/T528a-qa.md

## Round 0 verdict

FAIL (superseded by the last line of this file).

## Round 1

HEAD 8dcd48f + change set in `build-snap-T528a`; `build_axiomc.py` reuses every stage (binaries match the sources).

### Findings

- **F1 still open (FAIL, confirmed)** `compiler/link/linker.ax` `lnk_check_pinned_section_table`: one boundary still
  gives rc=0 and an image Windows cannot load. Repro: 92 placed `unsafe fn` at `0x1_4000_2000 + i*0x1000`, ordinary
  `_start` calling them, `axiomc build p.ax -o p.exe --profile freestanding`: 94 sections, SizeOfHeaders 0x1000, first
  section `.at.text` at RVA 0x2000 (nothing at 0x1000, no `.axpad`), "Exec format error". 91 and 93 functions run.
  Cause: with the table exactly full for one header page, `need_pad` is true, then `first` is computed for `total + 1`
  sections (0x2000), `lnk_has_section_at(ctx, first)` finds the pin there and the pad is not added, although the table
  without the pad still requires a section at 0x1000. Either add the pad at the RVA required by the final count (0x2000
  is then taken: reject with 347), or reject.
- F1, other cases (all as expected): pins from RVA 0x1000 run up to 92 functions (94 sections), 93 and 94 give 347;
  from 0x2000, 93 and 94 functions run with SizeOfHeaders 0x1200, 95 and 96 give 347; from 0x3000, 93 run, 94 give 347;
  `.text` larger than the hole, all-pinned images, 60 pins on one page, a 3-page pinned static, `-O1` run; RVA below
  0x1000 and below ImageBase give 347.
- F3 fixed: pins keep their addresses and the program runs with an extra `.obj`, a `.lib`, `-L -l`, `@link`, an object
  and an archive member calling back into a pinned exported fn, `--hardened`, `-O1`, `--low-memory`, kernel profile;
  unreferenced pinned items stay. A definition in both the model and an extra object gives
  `AX_LINK_DUPLICATE_SYMBOL`. `--format bin` takes `.obj` and refuses libraries. `--kind lib` with low pins works, with
  pins above 4 GiB gives 347 (D3). Multi-input links without pins (freestanding and hosted, obj / lib / `-l` / `@link`
  / kernel) are byte-identical to the HEAD compiler (`build-snap-T794`, no compiler or std change).
- F2: moved to T528b, `xfail: T528b` present; not a finding.
- Native evidence: mutating `V = 4u32` to `5u32` in a copy of `ux.ax` makes the task oracle fail.
- Notes (no FAIL): a pin more than about 1.87 GiB above ImageBase links but Windows does not load it
  (SizeOfImage 0x76001000 loads, 0x78001000 does not; `LNK_IMAGE_SIZE_LIMIT` is 0x80000000); `--kind dll` with pins
  still goes through COFF and gives 347 (D5 wording says "PE link", the code covers executables only).

### Gate run (round 1)

`taskgate` exit 0 (log `build-snap-T528a/_workspaces/artifacts/taskgate-T528a-r1.log`). `driver/dep_file/qa_cache_e2e_rtread`
passed inside the gate (3.0 s). The one XFAIL is `qa_image_low_addr_fn` (T528b). Affected-set rule as in round 0
(`tools/affected_map.txt` rows for diag, driver, link, lir, obj plus changed tests). The two `gc_icf` baseline
entries (T558f) were not counted against the task.

TOTAL 930 PASS 912 FAIL 0 SKIP 17 XFAIL 1
- planned: 594 ids (own 11, affected 566, smoke 37; deduplicated), 45 under selfhost/; ETA <= 56m07s at -j 2
- wall time: 3548.2 s (axtest 3472.1 s)
| part | ids | results | PASS | FAIL | SKIP | XFAIL | CACHED |
|---|---|---|---|---|---|---|---|
| own | 11 | 15 | 14 | 0 | 0 | 1 | 0 |
| affected | 566 | 885 | 867 | 0 | 17 | 1 | 0 |
| smoke | 37 | 58 | 58 | 0 | 0 | 0 | 0 |
| **total (dedup)** | 594 | 930 | 912 | 0 | 17 | 1 | 0 |
Cache: CACHED 0, miss 234, uncacheable 360, stored 197, dep_source exact, verification sample seed=None n=0 of 0 hits, mismatch none, rejected {}, producer snapshot
WEAK-NATIVE: 1 in the run; 0 in the task's own/changed tests
Baseline (`D:\projects\compiler\new lang\build-snap-T528a\_workspaces\baseline-failures.txt`): BASELINE OK
Failing ids: none
archcheck: clean (exit 0) archcheck: 279 files scanned, 0 violations
| b1_hello_O0 | 0.13 (+0.3 %) | 0.85 (+0.1 %) | 11.3 (-1.7 %) | rss_mb<=32 | PASS |
| b1_hello_O1 | 0.13 (+0.3 %) | 0.85 (+0.0 %) | 11.6 (-0.9 %) | rss_mb<=32 | PASS |
| b2_json_fmt_O1 | 13.02 (+0.1 %) | 24.58 (+0.1 %) | 38.8 (+0.5 %) | rss_mb<=64 | PASS |
| b3_intrinsic_ops_O1 | 17.60 (+0.0 %) | 45.74 (+0.0 %) | 58.9 (-0.2 %) | rss_mb<=128 | PASS |
| b4_gen_large_O1 | 8.25 (+0.5 %) | 26.94 (+0.0 %) | 60.5 (+0.3 %) | rss_mb<=192 | PASS |
MEMGATE PASS (5 workload(s))

After the gate, the snapshot was refreshed with the extended `qa_image_adversarial_oracle.py` (case `many` now sweeps
89..95 pinned ranges from RVA 0x1000 and 0x2000): `axtest -j 2 --no-cache tests/link/fixed_addr_image` gives TOTAL 4
PASS 2 FAIL 1 XFAIL 1; the failure is `qa_image_many_pins` ("92 pins from RVA 0x2000 cannot load"), the F1 repro.
`archcheck`: 0 violations. `taskctl changes`: no REFUSED line.

## Round 1 verdict

FAIL (superseded by the last line of this file).

## Round 2

Snapshot refreshed by me at 09:25 (HEAD 0cfe3f40 + change set, identical to the main tree; before that the bundle stamp was 09:21:08
and no refresh was running). `build_axiomc.py --out build`: rc=0, every stage reused, i.e. binaries match the sources; axiomc2 = axiomc3 =
48865c16ba43. The engineer's build log of the same inputs (`build/r2.log`) and mine use the reduced stage 1 bundle: no fallback WARNING.
The HEAD compiler used below is a copy of `build-snap-T559a/build/axiomc2.exe` (ca3e0393deb1; its `compiler/` equals HEAD, only `std/core`
of that snapshot is changed); both compilers were given the same `--std-root`.

### Findings

- **F4 (FAIL, confirmed)** `compiler/driver/pipeline.ax`, both `--kind lib` member writers (lines 14012 and 14061 of the snapshot): a
  library with a fixed-address item at 4 GiB or more fails with rc=1, no output file and **no diagnostic** (empty text; `--json` prints
  `"diagnostics":[]`, `"errors":0`). Same for overlays and placed items, freestanding and kernel, one or two modules, `--low-memory`.
  Repro: `@at(0xFFFF_8000_FEE0_0000) unsafe static LAPIC_ID: u32;` plus a `pub fn` that reads it;
  `axiomc build lapic.ax -o lapic.lib --profile kernel --kind lib`.
  Cause: this task made `coff_write_to_buf` return false for such addresses, but these two callers do not call
  `linker_check_coff_representable` first (the `--emit obj` and link paths do). Expected: `AX_LINK_AT_UNPLACEABLE` (SPEC-55 AXS-ADR-022
  item 3, AXS-ADR-050; the "COFF address of 4 GiB or more" acceptance criterion). HEAD builds the overlay library. The statement in round 1
  that `--kind lib` gives 347 there does not hold on this compiler.
- **F5 (FAIL, confirmed; regression against HEAD)** `compiler/driver/pipeline.ax`, `pinned_model` (needs `fs_exe`): a freestanding or kernel
  **DLL** that only uses an **overlay** at 4 GiB or more is refused with `AX_LINK_AT_UNPLACEABLE`. Repro:
  `@at(0x7_0000_0000) unsafe static REG: u32;`, an exported `getv` returning it, `--kind dll --profile freestanding`. The HEAD compiler
  builds it, and the DLL loads and reads the mapped address correctly (1234).
  Cause: a DLL link still goes through a COFF copy, and the overlay is now an absolute symbol that COFF cannot hold. ADR-0065 D2:
  "Overlays (absolute symbols) are never affected"; an overlay takes no room in the image and the code uses the literal address.
  Either give the DLL link the ObjModel, or do not let an overlay symbol alone refuse a DLL link.

### Attack on the layout (F1): fixed, no counterexample

- 570 random programs (seeds 11-13 x 110, 21-24 x 60): 1..196 pins (fn, static, zero and non-zero `static mut`, up to 3 pages, shared
  pages, unordered declarations, gaps from 0 bytes to 768 MiB) with 0..190 ordinary `@section` items and large `.text`-side tables, default /
  `-O1` / `--low-memory`. 510 linked: all load, all self-checks pass (exit 97), and an independent parser finds sections contiguous, raw
  ranges disjoint and each pin at its RVA with its bytes and permission. 60 rejected: each has its first pin below the first RVA that the
  final table allows (checked on the same program moved up by 4 MiB).
- Exact counts, 1 / 2 / 10 pins among ordinary sections, 93..97 and 195..198 sections, first pin at 0x1000..0x4000: 81 run, 27 rejected, all
  as required. Both ways to close the first hole (`.axpad`, padded SizeOfHeaders) occurred.
- Limits: the last page and the last 4 bytes below 0x77000000 run; one byte past it, 0x77000000 itself, 2 GiB and 4 GiB offsets are
  rejected (no 32-bit wrap). Writable sections before a 1.8 GiB hole, 500 pins + 300 ordinary sections (802) and 2000 pins (2002) run.
  First fit never caused a wrong rejection in these cases; the documented limit remains.
- Section limit 65535 and SizeOfImage 0x77000000: supported. 802 and 2002 sections load; an image without pins of 0x76ff3000 loads and
  0x77003000 does not. Nothing in `compiler/link` or the tests depends on 96 any more. Measured on this Windows version only.
- Pin in a DLL: a placed item is refused with 347 for all addresses. Our DLLs have DYNAMIC_BASE, so an exact address cannot be
  promised, and D2 forbids a silent move; no acceptance criterion needs it. Accepted, but D2 / D5 do not say it (follow-up). Overlays: F5.

### F3 and images without pins

- 270 links with an extra `.obj`, `.lib`, `-L -l`, `@link`, kernel32 import, a 100-section object / archive member, `--hardened`, kernel
  profile, 1..93 pins, the object calling back into a pinned function: 240 run with the right value, 30 rejected, all correctly.
- 199 builds without pins (70 `tests/run` programs, the freestanding tests as PE and `.obj`, multi-input links, dll, lib; default, `-O1`,
  `--low-memory`, `--hardened`): 199 identical to the HEAD compiler (192 files byte for byte, 7 equal failures).

### Suspicion about images WITHOUT pins: confirmed, at HEAD and in the snapshot (outside this task)

- Ordinary `@section` items, freestanding: 93 and 94 sections run; 95, 96, 97, 196, 197 link with rc=0 and Windows refuses them
  (ERROR_BAD_EXE_FORMAT, 193): SizeOfHeaders is 0x1200 or more and the first section is still at RVA 0x1000. Same result for both compilers.
- An extra object with `.bss` of 0x77000000 bytes: SizeOfImage 0x77003000, rc=0, does not load (193); 0x76ff0000 loads. Same for both.
- Cause: `linker_assign_rvas` starts at SectionAlignment, and `LNK_IMAGE_SIZE_LIMIT` is 0x80000000.

### Follow-ups (not counted against the task)

- `compiler/diag/json.ax` `write_data` prints integers with `val as u32`: `data.address` and `data.image_base` of 347 are wrong for every
  PE image (0x1_4000_0000 is printed as 1073741824, 0x1_4100_0000 as 1090519040, 0xFFFF_8000_FEE0_0000 as -18874368). Old defect outside the
  task paths, the task passes the right value, but SPEC-55 AXS-ADR-050 promises these fields. The text output names neither symbol nor address.
- T528b (F2): the address is also cut to 32 bits before the intrinsic test: a placed `fn` at 0x1_0000_1000, 0x7_0000_2000 or
  0xFFFF_8000_0000_1000 is dropped silently as well.
- ADR-0065: state the DLL rule, the 0x77000000 limit and the padded SizeOfHeaders.
- New task for images without pins (above).

### Native evidence

A copy of the new `mixed` case with every expected value off by one fails on the first image that runs (exit 1, want 97).

### Gate run (round 2)

`tools/taskgate.py --task T528a --compiler build/axiomc2.exe -j 2 --exclude-requires axiom0-internal`: exit 0, log
`build-snap-T528a/_workspaces/artifacts/taskgate-T528a-qa-r2.log`. All 595 ids finished before the usage-limit cut-off; no rerun or
timeout. The refreshed snapshot has the same compiler (48865c16ba43) and HEAD. Affected set: `tools/affected_map.txt` rows for diag,
driver, link, lir, obj plus changed tests. The two T558f baseline tests were not counted against the task.

TOTAL 931 PASS 913 FAIL 0 SKIP 17 XFAIL 1 (XFAIL is `qa_image_low_addr_fn`, T528b)
- planned: 595 ids (own 11, affected 567, smoke 37; deduplicated), 45 under selfhost/; ETA <= 40m54s at -j 2
- wall time: 2516.9 s (axtest 2479.6 s)
| part | ids | results | PASS | FAIL | SKIP | XFAIL | CACHED |
|---|---|---|---|---|---|---|---|
| own | 11 | 15 | 14 | 0 | 0 | 1 | 0 |
| affected | 567 | 886 | 868 | 0 | 17 | 1 | 244 |
| smoke | 37 | 58 | 58 | 0 | 0 | 0 | 41 |
| **total (dedup)** | 595 | 931 | 913 | 0 | 17 | 1 | 278 |

Ids per group, 0 failing: abi 1, build 2, build_native 1, conformance 45, diff 2, driver 39, encode 1, examples 1, ffi 1, fmt 1, fuzz 1, hir 1, inspect 1, lex 1, link 63, link2 2, lir 78, mc 47, mir 1, modules 38, obj 3, opt 1, opt2 1, parse 1, perf 1, programs 1, resolve 1, run 158, selfhost 45, std 1, tools 1, typeck 1, ui 50, unit 2, verify 1

- unmatched changed files: none
- Cache: CACHED 278, miss 37, uncacheable 360, stored 0, dep_source exact, verification sample seed=457589094 n=20 of 198 hits, mismatch none, rejected {}, producer snapshot
- WEAK-NATIVE: 1 in the run; 0 in the task's own/changed tests
- Baseline (`D:\projects\compiler\new lang\build-snap-T528a\_workspaces\baseline-failures.txt`): BASELINE OK
- Failing ids: none
- archcheck: clean (exit 0) archcheck: 279 files scanned, 0 violations
- memgate: PASS (exit 0, 12.9 s, milestone M2)
- MEMGATE PASS (5 workload(s))

The two tests added in this round were run after the gate in the refreshed snapshot (`axtest -j 2 --no-cache
tests/link/fixed_addr_image`): TOTAL 6 PASS 4 FAIL 1 XFAIL 1. The failure is `qa_image_high_addr_containers` (F4 and F5: three failed
checks); `qa_image_mixed_sections` passes. F4 and F5 must make the failing test pass without weakening it.

## Round 2 verdict

FAIL (superseded by the last line of this file).

## Gate after unblock

HEAD ad81f90 + change set in `build-snap-T528a`; axiomc2 == axiomc3 == 816106b8e61f, every build stage reused.

### Findings

- **F6 (FAIL) An extra object that names an overlay below 4 GiB in a DLL silently gets a wrong address.**
  Repro: `@at(0x20000000) @no_mangle unsafe static REG: u32;` in a DLL, plus a GNU `as` object with `movabs $REG, %rax`;
  `axiomc build p.ax r.obj -o p.dll --kind dll --profile freestanding`, rc=0. Expected 0x20000000 (SPEC-55 AXS-ADR-023 item 1: a
  relocation to an absolute symbol resolves to exactly A). Actual 0x7ff7e2a20000 with the DLL loaded at 0x7ff942a20000, that is
  A + (load base - 0x180000000). Cause: `pe_populate_reloc_section` (`compiler/link/linker.ax:5263`) writes a DIR64 base relocation for
  every ADDR64 relocation, also when the target symbol is absolute (`objdump -p`: reloc at 1052). Such relocations must be skipped, in
  both the count and the fill loop.
  Not a regression: HEAD also gives a wrong address (that of an ordinary data slot), and HEAD's linker has the same defect when the absolute
  symbol and its user come from two extra objects. Executables get the right address.
- **F7 (FAIL against ADR-0065 D8 and the gate request) An overlay of 4 GiB or more that an extra object names gives an unexplained
  undefined symbol.** Same program at 0x700000000: `AX_LINK_UNDEFINED_SYMBOL: undefined symbol 'REG' ... referenced by 'r.obj'`, although
  the source declares REG. D8 says "If a relocation does name it, D3 applies" (`AX_LINK_AT_UNPLACEABLE`). The code in
  `pipe_emit_fixed_overlay` (`pipeline.ax:7799`) sees only names in its own object model, never those of extra inputs. No wrong output
  is written. HEAD links it with a wrong address. If the architect accepts the present message, D8 and the last check of the new test
  must say so.

Regression test for both: `qa_image_named_overlay.test` (new; fails on exactly these two checks, its two executable checks pass).

### Notes (not counted)

- `@export("REGX")` on an overlay static is silently ignored: no REGX symbol in the object, no DLL export, and an object that uses REGX gets
  an undefined symbol, also in an executable. HEAD emitted REGX, but at a wrong address. A placed static keeps its export name. SPEC-26
  says that `@export` on a static exports it, so it needs support or a diagnostic. For the architect.
- `--kind obj` with several modules writes only the first module, without a message; the same at HEAD.
- A placed `fn` at an address whose low 32 bits are small (0x700001000, 0xFFFF800000001000) disappears from `.obj`/`.lib` with rc=0; the same
  at HEAD. This is F2, owned by T528b.
- JSON addresses are still numbers (T528f).
- `qa_pinned_vma_zero_oracle.py` has CRLF in the working copy; git normalises it.

### Checks

| Check | Result |
|---|---|
| Scope | Against the round 2 state, only `pipeline.ax` and `writer.ax` changed in the compiler; `compiler/link` identical. `changes`: no REFUSED |
| F4, F5 | Fixed. Matrix of 1320 builds (freestanding/kernel; 5 addresses; 1-3 modules; overlay, placed static, placed fn, mixed; lib, obj, `--emit obj`, dll; default, `--low-memory`, `-O1 --jobs 4`): 1224 as expected, and the other 96 are the multi-module `--kind obj` note above. Every rejection has `AX_LINK_AT_UNPLACEABLE` and leaves no file |
| High overlay in a DLL | Builds, loads and reads the mapped 1234; a placed item in a freestanding or kernel DLL is rejected |
| Naming the symbol from Axiom | Direct read, `address_of`, `as usize`, dereference, generic, closure, with and without `-O1`: right value, no symbol in the object. A pointer, array or struct static initialiser is rejected by the type checker. A `static usize` holding the address gives a meaningless value, identical at HEAD and for ordinary statics. `static_addr` was not tested in a DLL. No debug-information option was found |
| COFF conversion | `coff_write_to_buf` in `compiler/driver`: the import and one call, in `pipe_model_to_coff`. All callers read: each false is reported first. The "too large" text was judged by reading only |
| Unwritable output path | rc=1 without a message for lib, obj and dll, the same at HEAD |
| Without fixed addresses | 298 builds (exe, obj, lib, dll) identical to HEAD, 0 different |
| Layout repeat | 40 random programs (36 run, 4 correctly rejected); exact section counts: 81 run, 27 rejected |
| Native evidence | Changing the expected text of `qa_image_high_addr_containers.test` makes it fail; restored |

### Task gate

`python tools/taskgate.py --task T528a --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2`: exit 1.
599 ids (own 13, affected 569, smoke 38, deduplicated), derived by taskgate from the change set; 39 ids deferred.
**TOTAL 937 PASS 918 FAIL 1 SKIP 17 XFAIL 1**; cached 0, mismatch none; WEAK-NATIVE 0; unmatched files none; archcheck 0 violations; memgate PASS.

The one failure, `driver/dep_file/qa_cache_e2e_rtcreate.test`, hit its 10 s limit (10.5 s) and is not in the baseline. Run alone afterwards it
passes with `--timeout-scale 6` and with the normal limit, so it is treated as load and not counted.

The gate was planned before `qa_image_named_overlay.test` existed. In the refreshed snapshot `axtest --no-cache tests/link/fixed_addr_image
tests/link/fixed_addr` gives TOTAL 18 PASS 16 FAIL 1 XFAIL 1; the failure is that new test (F6, F7).

## Gate after unblock, verdict

FAIL (superseded by the last line of this file).

## Round 1 after unblock

Gate in `build-snap-T528a` at HEAD 326d50e1 + change set (the checks before the gate at 1842883d; the commit between them changes only tools
and reports). The build was stale (`compiler/elf` is an input), so it was rebuilt from stage 1: axiomc2 == axiomc3 == 8caf20aebb4feb45,
stage-0 guard OK, the same binary as the engineer's.

### Findings

None that fails the task. F6 and F7 are fixed.

### For the architect

1. **Hosted DLLs with a placed `fn` worked at HEAD and are now rejected.** ADR-0065 D7 and SPEC-55 AXS-ADR-023 say that a placement in a DLL
   is always rejected, so the change follows the norm. The reason in the engineer's report is right for statics only (HEAD: the initialiser is
   lost, reads 0). For a placed `fn` at 0x21000000 HEAD's DLL returns the right value for direct and pointer calls, and once the program uses
   the function's address there is code at 0x21000000 that an outside caller can run. A `fn` placed relative to the DLL itself
   (`@at(fn_addr(foo) + 0x100)`) also has the right address and calls correctly at HEAD; the D7 reason "no address in a DLL is fixed" does not
   apply to it. Of the 53 `@at`/`@addr` programs under tests/run and tests/conformance/p13, 22 built as a hosted DLL at HEAD and are
   refused now. Confirm D7 for hosted functions, or limit it to statics and unhosted profiles. The diagnostic also proposes
   `--format bin with --profile freestanding`, which does not help here (T528f).
2. **`tools/affected_map.txt` on main has no row for `compiler/elf` (T066b).** `taskgate.py` stops with exit 2 for every task. The row
   `compiler/elf -> tests/link/elf_image` passes `--check-map`. It was added only in this snapshot for the gate run and removed afterwards;
   it is not part of T528a.

### Notes (not counted)

- When one link has both a named wide overlay and a really undefined symbol, only `AX_LINK_AT_UNPLACEABLE` is shown; the undefined symbol
  appears once that is fixed.
- `--kind lib` with a wide overlay `REG` and an extra object that itself defines a global `REG` is now `AX_LINK_DUPLICATE_SYMBOL`; with an
  overlay below 4 GiB, and at HEAD, it builds. Such a library is ambiguous anyway.
- A wide overlay inside an input `.lib` that an extra object names is still an undefined symbol, as at HEAD: the library does not contain it.
- The notes of the previous section (`@export` on an overlay, multi-module `--kind obj`, unwritable output path) are unchanged.

### Checks

| Check | Result |
|---|---|
| Scope | Diff against the gated state: only the base relocation test, the overlay checks for DLL and lib, and the hosted DLL rejection moved |
| F6, DLL loaded away from its preferred base | Overlay at 0x20000000 and 0xFFFFFFFC exact, also with an addend; ordinary ADDR64 slots rebased; two extra objects in both orders, freestanding and hosted; all slots absolute gives the 12-byte dummy block; 3000 absolute slots between 3000 ordinary ones: `.reloc` 6096 bytes, as computed |
| F7 | 0x1_0000_0000, 0x7_0000_0000, 0xFFFF_8000_FEE0_0000, dll and lib, with and without `--low-memory`: `AX_LINK_AT_UNPLACEABLE`, no file. Undefined symbol alone: own diagnostic. An object's own local `REG` is not confused with the overlay |
| Archive members | Linked member: exact address or `AX_LINK_AT_UNPLACEABLE`; member not linked: no effect |
| Overlays loaded into the DLL link | No new rejection: two overlays at one address, overlays in 0x180000000..0x180003000, equal private names in two modules. Two modules with one `@no_mangle` name at different addresses: duplicate symbol again, as at HEAD |
| Hosted DLLs without placements | Overlays (constant and dynamic address) and exports build and give the same values as HEAD. `image(...)` bindings do not exist yet (same error at HEAD) |
| Hosted executables | 53 of 53 `@at`/`@addr` programs byte-identical to HEAD |
| F4/F5 matrix | 1320 builds, same result as in the previous section |
| Without fixed addresses | 298 builds (exe, obj, lib, dll) identical to HEAD, 0 different |
| Layout repeat | 30 random programs (27 run, 3 correctly rejected); exact section counts 81 run, 27 rejected |
| `tests/link/elf_image` | All pass with this task's `compiler/link` |
| Own tests | `axtest --no-cache` on elf_image, fixed_addr_image, fixed_addr: TOTAL 22 PASS 21 FAIL 0 XFAIL 1 (T528b). `qa_image_named_overlay.test` unchanged, passes |
| New test | `qa_image_archive_overlay.test`: passes; the compiler of the previous gate fails 2 of its checks; a changed expected address makes it fail (restored) |

### Task gate

`python tools/taskgate.py --task T528a --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --changed
@<the snapshot's changed files>` (explicit list because of the temporary map row): exit 1.
602 ids (own 15, affected 574, smoke 37, deduplicated), 39 deferred, derived by taskgate from the change set.
**TOTAL 938 PASS 919 FAIL 1 SKIP 17 XFAIL 1**; cached 0, mismatch none; WEAK-NATIVE 0; unmatched files none; archcheck 0 violations; memgate PASS.

The one failure, `driver/dep_file/qa_cache_e2e_stdedit.test`, is not in the baseline: it needed 10.5 s of its 10 s limit, and its own output
says OK with exit code 0. Alone it passes with the normal limit and with `--timeout-scale 6`, so it is load, not the task. Its sibling
`qa_cache_e2e_rtcreate.test` did the same in the previous gate; the 10 s limit is too short for a loaded machine.

VERDICT: PASS round=1
