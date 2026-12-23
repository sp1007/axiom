# T066b QA (gate_model sonnet)

## Round 0

Snapshot `build-snap-T066b` (HEAD ad81f90 + change set; HEAD fe1a68cf adds board files only). Compiler under test `build/axiomc2.exe`. Linux runs on WSL Ubuntu-26.04. No product file edited.

Result: the writer is sound on everything tried except one silent-wrong-image defect (F1), which is enough to fail.

### Findings

**F1 (FAIL). User sections are dropped or rejected by NAME PREFIX.** `compiler/elf/image.ax` `elf_classify` (line 152) drops any section whose name starts with `.pdata`, `.xdata`, `.drectve`, `.debug`, `.axmeta`, `.axmir` or `.axlto`. References to their symbols are patched to the image base (0x400000 + offset) with no diagnostic, and the program runs and exits 0.

Repro = `tests/link/elf_image/qa/sections.ax` (`@section(".debug_table")`, `@section(".xdata_user")`, `@section(".axmetax")` statics holding 1234, 5678, 9012). Expected, and what the Windows PE build prints: `1234 5678 9012`, exit 0. Linux image: `282584257676671` three times (ELF header bytes), exit 0. The symbols are also missing from `.symtab`. Regression test: `tests/link/elf_image/qa_sections.test` (FAILS now).

Same defect, loud variant: `elf_check_inputs` matches the prefix `.tls`, so `@section(".tlsdesc") static mut V: i64 = 5` is rejected with "thread_local data (.tls section) is not supported yet".

Names the compiler itself emits (`compiler/backend/session.ax`, `compiler/obj/coff.ax`, `compiler/driver/pipeline.ax`, `compiler/artifact/container`): `.text`, `.rdata`, `.data`, `.bss`, `.xdata`, `.pdata`, `.drectve`, `.axmeta`, `.axmir`, `.axlto`, and `.tls` / `.tls$...` for thread_local. Everything else comes from the user (`@section`). So the fix can:
- match the metadata names EXACTLY (`.pdata`, `.xdata`, `.drectve`; `.axmeta` / `.axmir` / `.axlto` are already skipped by exact name in the COFF loader, `linker.ax` `is_link_meta`), and match TLS as exactly `.tls` or the prefix `.tls$`;
- not drop `.debug*` by name: the compiler emits no such section here, and the loader already skips discardable sections by characteristics.

A relocation into a dropped section CAN be diagnosed: in `elf_filter_relocs`, `rva` holds the section index, so for every kept relocation `elf_target_section(ctx, r)` gives the target section (direct or through the global) and `classes[target.rva] == ELF_CLASS_DROP` identifies it. Report a link error there (and for an `@entry` symbol in a dropped section). This stays needed after exact matching, because a user can still write `@section(".pdata")`. `.pdata` -> `.text` relocations are removed first (their source is dropped), so they do not trigger it.

### Notes (not blocking)
- N1: `elf_find_stack0` stores into the FIRST matching global only; the report says every one. `std` has one; fix the sentence or the code.
- N2: the "skips with a clear reason when WSL is absent" path prints the reason to stderr and the test still reports PASS, not SKIP.
- N3 (architect): pinned `@at`/`@addr` sections are rejected, so AXS-ELFS-038 (also freestanding) has no owner task that I found; rejection is loud, so acceptable here. `.tls` / pinned / W+X use `AX_LINK_BAD_OBJECT`, while AXS-ELFS-058 asks `AX_TARGET_UNSUPPORTED_OP` with a source position: T651b must report `thread_local` and hosted `@at` that way (today a hosted `@at` static ends as undefined `__imp_VirtualQuery`). No code change needed in T066b for this.
- N4 (architect): AXS-ELFS-036 weak / COMDAT resolution is not implemented by this writer (the COFF loader has no weak externals, so an unresolved one is loud). T066c does not clearly own it.
- N5 (architect, pre-existing compiler defect): `@align(64) static mut A: [3]u8` is not aligned. The object puts it at `.data` offset 24 in a 16-byte aligned section; the Windows PE build also prints address % 64 = 24. Not the ELF writer.
- N6 (pre-existing): two modules each with a private generic of the same name give `AX_LINK_DUPLICATE_SYMBOL id_I1E`.
- N7: a symbol of a zero-size section gets address 0x400000 when its whole class is empty (only reachable freestanding, and nothing can be read through it).
- SIGPIPE: ignoring it in `_start` is accepted (matches Windows: a write to a closed pipe fails and the program keeps its exit code). Children inherit it; T651e should restore the default when it starts processes.
- Mode 0755: moved to T651e, not counted.
- Unbounded recursion dies by SIGSEGV on the guard page (no message), as expected.
- Main tree: another task is editing `compiler/link`; `compiler/elf` and both probes build `LinkerContext` / read `MergedSection` and `GlobalSymbol`, so re-test after that lands.

### Acceptance list
| Point | Result |
|---|---|
| Probe links `--emit=obj` objects, exact stdout + exit code in WSL (UTF-8, >4 args, .data/.bss, deep stack, panic 101, non-zero exit) | PASS (engineer's oracle) |
| readelf clean, no W+X, stack not executable, deterministic, one object = several objects | PASS |
| Negative: undefined, duplicate, out of range | PASS |
| Skip without WSL | PASS with N2 (by code reading) |
| Gate, warning-free, archcheck | PASS |
| Correct image for accepted input | FAIL (F1) |

### Evidence
- Oracle run directly: `ELF-IMAGE-OK`, no skip note. Mutations, each caught: wrong expected line; patched greeting byte in the image; one patched byte in the print stub (GNU `as` comparison); `PT_GNU_STACK` flags 7; a `PT_LOAD` with flags 7.
- Own programs: three objects in orders 123 / 321 / 213 (>800 KB `.bss`, 160 KB `.rodata`, addresses of strings stored in data, cross-object calls), repeat link byte-identical, `--gc-sections` same output; one 1.5 GB `.bss` links; 2.4 GB and 4.4 GB fail with diagnostics 114 / 116 and no file.
- argc / argv / envp with 0, 1, 3 (empty, spaced, UTF-8) and 300 arguments, empty and 2-entry environment, argv[argc] = 0, initial rsp % 16 = 0; `--stack-reserve` 1 byte; default reserve 1 MiB equals the PE default; 20000 prints into `head -n 1` keep exit code 3.
- Relocations (absolute symbol): REL32 at +2^31-1 and -2^31 accepted with the exact field, one beyond refused; ABS32 0 and 2^32-1 accepted, 2^32 and -1 refused; ABS64 value exact. Section alignment 16 / 4096 / 8192; zero-size sections; `gc_roots` keeps a root.
- `readelf -lSW`: RX / R / RW(.data + .bss) / GNU_STACK RW, page-congruent, no overlap.
- Stubs by reading: stack alignment at the `ax_main` and hook calls, preserved registers, mmap failure check.

### Tests added
`qa_bounds.test` (relocation limits, image too large, alignment, empty sections, GC root): PASS. `qa_sections.test` (F1): FAIL.
`link/elf_image` after adding: TOTAL 3, PASS 2, FAIL 1.

### Task gate (before adding my tests)
`python tools/taskgate.py --task T066b --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --extra`: exit 0, `TOTAL 63 PASS 63 FAIL 0 SKIP 0 XFAIL 0`, BASELINE OK, memgate PASS.

### taskgate T066b
- planned 40 ids (own 1, affected 2, smoke 38), 1 under selfhost/; change set 16 files (report, `compiler/README.md`, `compiler/elf/*`, `tests/link/elf_image/*`); CACHED 13, VERIFY-SAMPLE 20 of 26 hits; wall 816.8 s.

| part | ids | results | PASS | FAIL | SKIP | XFAIL | CACHED |
|---|---|---|---|---|---|---|---|
| own | 1 | 1 | 1 | 0 | 0 | 0 | 0 |
| affected | 2 | 2 | 2 | 0 | 0 | 0 | 0 |
| smoke | 38 | 61 | 61 | 0 | 0 | 0 | 13 |
| total (dedup) | 40 | 63 | 63 | 0 | 0 | 0 | 13 |

| memgate workload | arenas MiB | heap_peak MiB | rss MB | status |
|---|---|---|---|---|
| b1_hello_O0 | 0.13 (+0.3 %) | 0.84 | 11.3 | PASS |
| b1_hello_O1 | 0.13 (+0.3 %) | 0.85 | 11.5 | PASS |
| b2_json_fmt_O1 | 13.02 (+0.1 %) | 24.58 | 38.7 | PASS |
| b3_intrinsic_ops_O1 | 17.60 | 45.74 | 58.9 | PASS |
| b4_gen_large_O1 | 8.25 (+0.5 %) | 26.94 | 60.5 | PASS |

One group per smoke id: abi, build, build_native, conformance, diff (2), driver, encode, examples, ffi, fmt, fuzz, hir, inspect, lex, link, link2, lir, mc, mir, modules, obj, opt, opt2, parse, perf, programs, resolve, run (2), selfhost, std, tools. Affected: the `elf_image` users plus `build`.

Verdict of round 0: FAIL.

## Round 1

Snapshot `build-snap-T066b` (HEAD 1854dbb + change set, identical to the main tree for every file of the task). No compiler or std commit since `build/axiomc2.exe` was built. No product file edited; no test added in this round.

Result: F1 and N1 are fixed. No new blocking finding.

### F1
- Exact names: 28 user sections near the owned names (`.PDATA`, `.Pdata`, `.pdata2`, `.pdata_x`, `.pdata_long_name`, `.xdataz`, `.xdata_user`, `.XDATA`, `.drectve2`, `.drectv`, `.axmetax`, `.axmet`, `.axmirror`, `.axlto_x`, `.axmeta$x`, `.debug`, `.debug$S`, `.debugger_long`, `.debug_table`, `.debug_tabs`, `.tlsx`, `.tls_long_name`, `.TLS`, `.tl`, `.rdata$zz`, `.data$q`, `pdata`, `.text.q`), each with its own value: the Linux image prints exactly what the Windows PE build prints.
- Second barrier: for `.pdata`, `.xdata`, `.drectve`, `.pdata$mine`, `.xdata$mine`, each referenced from code (static), by a call, from a data table only, and as the `@entry` of a freestanding program: `AX_LINK_BAD_OBJECT` naming symbol and section, exit 1, no file.
- `.axmeta`, `.axmir`, `.axlto`: the shared COFF loader skips these exact names before the writer sees them, so the error is `AX_LINK_UNDEFINED_SYMBOL` naming the symbol only; no file. The Windows build of a `.axmeta` user static gives the same error, so this is existing behaviour of `compiler/link`, not of this task (N8).
- No false positive: a `--panic unwind` object with `.xdata` and `.pdata`, linked with stubs for the three `__ax_unwind_*` symbols, links with and without `--gc-sections` and runs (`drop`, `9`, exit 0).

### N1
Two modules with `static mut __ax_linux_stack0`, both link orders, run with two arguments: both read argc = 3.

### Tests
- My `qa_sections.test`, `qa_bounds.test` and `qa/` are unchanged (times before the fix round) and PASS; `qa_sections` failed in round 0.
- New cases of the main oracle fail when broken: wrong expected section value; wrong expected symbol of the dropped-data case; a kept-section object expected to fail; wrong expected count of stack statics. Unmodified copy: `ELF-IMAGE-OK`.
- Round 0 WSL runs repeated with a probe built from the new writer: same outputs (three link orders, `--gc-sections`, argument and environment cases, guard page, closed pipe, byte-identical relink, no `readelf` warning).

### Notes
- N2 to N7 of round 0 stand (N1 closed).
- N8 (architect): a user `@section(".axmeta" | ".axmir" | ".axlto")` fails on both targets with a bare undefined symbol; a diagnostic naming the reserved section belongs in `compiler/link` or the front end.
- The implementer's remark that `compiler/link/pe.ax` merges long `.debug*` and `$` names by their first 8 bytes is for the architect; values stay correct here.

### Task gate
`python tools/taskgate.py --task T066b --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --extra`: exit 0.

### taskgate T066b
- planned 42 ids (own 3, affected 4, smoke 38), 1 under selfhost/; change set 28 files; CACHED 8, VERIFY-SAMPLE 20 of 26 hits; wall 364.5 s.
- `TOTAL 63 PASS 63 FAIL 0 SKIP 0 XFAIL 0`, BASELINE OK, WEAK-NATIVE 0, archcheck 279 files 0 violations, smoke-check OK.

| part | ids | results | PASS | FAIL | SKIP | XFAIL | CACHED |
|---|---|---|---|---|---|---|---|
| own | 3 | 3 | 3 | 0 | 0 | 0 | 0 |
| affected | 4 | 4 | 4 | 0 | 0 | 0 | 0 |
| smoke | 38 | 59 | 59 | 0 | 0 | 0 | 8 |
| total (dedup) | 42 | 63 | 63 | 0 | 0 | 0 | 8 |

| memgate workload | arenas MiB | heap_peak MiB | rss MB | status |
|---|---|---|---|---|
| b1_hello_O0 | 0.13 (+0.3 %) | 0.84 | 11.3 | PASS |
| b1_hello_O1 | 0.13 (+0.3 %) | 0.85 | 11.6 | PASS |
| b2_json_fmt_O1 | 13.02 (+0.1 %) | 24.58 | 38.8 | PASS |
| b3_intrinsic_ops_O1 | 17.60 | 45.74 | 58.9 | PASS |
| b4_gen_large_O1 | 8.25 (+0.5 %) | 26.94 | 60.5 | PASS |

## Files changed
- tests/link/elf_image/qa_bounds.test
- tests/link/elf_image/qa_sections.test
- tests/link/elf_image/qa/qa_oracle.py
- tests/link/elf_image/qa/elf_probe.ax.in
- tests/link/elf_image/qa/sections.ax

VERDICT: PASS round=1
