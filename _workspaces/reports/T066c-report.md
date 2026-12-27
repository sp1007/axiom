# T066c — E16.9 — ELF64 relocatable object writer/reader and GNU `ar` archives

## Summary
Implemented the standalone ELF64 relocatable object (`ET_REL`) writer/reader and deterministic GNU `ar` static archive (`.a`) writer/reader in `compiler/elf/`, following `spec/SPEC-80-linux-x86-64-elf-static.md` §3 (`AXS-ELFS-021..026`, `-028`, `-029`) and `spec/decisions/ADR-0068-linux-host-first.md` D3.

### `compiler/elf/object.ax` (`module compiler.elf.object`)
- Emits deterministic 64-byte `Elf64_Ehdr` (`\x7FELF`, `ELFCLASS64`, `ELFDATA2LSB`, `ET_REL`, `EM_X86_64`, `EV_CURRENT`, `e_shstrndx`), `Elf64_Shdr[]`, `.symtab`, `.strtab`, `.shstrtab`, and `.rela.<sec>` (`AXS-ELFS-021`, `-022`, `-026`).
- Supports `SHT_PROGBITS` (`.text`, `.rodata`, `.data`, non-allocated `.axmeta`/`.axmir`/`.axlto` with `sh_flags = 0`, `AXS-ELFS-023`), `SHT_NOBITS` (`.bss`), `SHT_GROUP` (`GRP_COMDAT = 0x1`) with `SHF_GROUP`, and `SHF_TLS`.
- Enforces the local-before-global `.symtab` invariant (`sh_info` = exact index of first non-`STB_LOCAL` symbol) with deterministic name-sorted ordering, `STT_SECTION`, `STT_FUNC`, `STT_OBJECT`, `STT_TLS`, `STB_WEAK`, and `SHN_ABS` (`0xFFF1`) symbols (`AXS-ELFS-024`, `-025`).
- Maps relocations `R_X86_64_64`, `R_X86_64_PC32`, `R_X86_64_PLT32`, `R_X86_64_GOT32`, `R_X86_64_32`, `R_X86_64_32S` (`ELF_RELOC_X86_64_32S`), and `R_X86_64_TPOFF32` with explicit 64-bit signed `r_addend`.
- Reads ELF64 `ET_REL` objects (including GNU `as` objects with on-demand `STT_SECTION` symbol materialization) with overflow-safe bounds checks and structured error codes (`ELF_OBJ_ERR_*`, mapped to `AX_LINK_BAD_OBJECT`) for null, truncated, bad magic, wrong class, wrong endianness, wrong version, wrong type, wrong machine, malformed headers/sections/symtab/rela/group (`AXS-ELFS-028`).

### `compiler/elf/archive.ax` (`module compiler.elf.archive`)
- Emits deterministic GNU `ar` archives (`!<arch>\n`, 60-byte ASCII headers with zeroed `ar_date`/`ar_uid`/`ar_gid`/`ar_mode`, `` `\n `` trailer, even-byte `\n` padding) with big-endian `"/"` symbol table and optional `"//"` extended filename table (`/` + `\n` terminated) for member names > 15 bytes (`AXS-ELFS-029`).
- Reads both self-emitted and GNU `ar`-created `.a` archives with strict magic, header trailer, decimal size, bounds, `"/"` symbol table (count/offset/string/member-offset resolution), and `"//"` longname table validation (`AR_ERR_*`), plus `gnu_ar_find_symbol`.

### `tests/obj/elf_object/`
- `elf_obj_probe.ax.in`, `elf_object_oracle.py`, `elf_object.test`:
  1. Synthetic ELF64 write determinism (byte-identical), round-trip, `readelf -a`/`nm`/`objdump -dr` warning-free in WSL, `SHN_ABS` (`LAPIC_BASE = 0xfee00000`), `SHT_GROUP`/`GRP_COMDAT`, `STB_WEAK`, non-alloc `.axmeta` (no `SHF_ALLOC`), and all relocation types (`64`, `PC32`, `PLT32`, `32`, `32S`).
  2. Real Axiom program (`print` UTF-8, `mix7` 7-argument call, 16 KiB stack array, exit 42) compiled with `axiomc build --emit=obj`, converted to ELF64, round-tripped, checked warning-free with `readelf -a`/`nm`/`objdump -dr`, linked with GNU `ld -static` + ADR-0068 `_start` assembly stub in WSL, and executed via `wsl.exe --exec` verifying UTF-8 stdout, `1234567\n`, and exit code `42`.
  3. Reading and round-tripping a foreign GNU `as` object (`.text`, `.rodata.str1.1`, `.data`, `.bss`, `.weak`, `SHN_ABS`, `STT_SECTION` relocs). Note: `clang` is not installed in WSL, so the optional `clang --target=x86_64-linux-gnu -c` branch skipped cleanly.
  4. Deterministic GNU `ar` write (short + >15-char member names, byte-identical), read back, symbol lookup (`gnu_ar_find_symbol`), GNU `ar t` / `nm --print-armap` check, and reading an archive produced by GNU `ar rcs`.
  5. Negative tests: empty object, truncated header, bad magic, `ELFCLASS32`, `ELFDATA2MSB`, `ET_EXEC`, `EM_AARCH64`, truncated archive, bad archive magic, corrupt `` `\n `` trailer, corrupt decimal size, corrupt `"/"` symbol count.

## Verification (in `build-snap-T066c/`)
- Stage-3 build (`build_locked.py -- python tools/build_axiomc.py --stage 3 --out build --cache-dir ..\_workspaces\artifacts\compiler-cache`):
  - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 8ca2cdfd0dc55b8b4a22fa7864a4aafe5e6b299d84471acf95be8dbda0808fcf` (11347456 bytes)
  - `STAGE0-GUARD OK` (7 smoke programs byte-identical)
  - `BUILD-AXIOMC OK`
- `axtest.py obj/elf_object`: `TOTAL 1 PASS 1 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`)
- `axtest.py obj/elf_object link/elf_image` (prior to CRLF fix on `ELF-OBJECT-OK\n`): `link/elf_image` 3/3 PASS (`WEAK-NATIVE 0`)
- `axtest.py --smoke`: `TOTAL 57 PASS 57 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 1`, pre-existing unrelated smoke test)
- `python tools/archcheck.py`: `293 files scanned, 0 violations`
- Note: `compiler/elf/mod.ax` and `compiler/diag/code.ax` are outside T066c `paths` and were not modified; `compiler.elf.object` and `compiler.elf.archive` are standalone modules ready for T066 driver wiring.

## Round 1 (QA Fix)
Fixed QA round-0 Finding 1 (`_workspaces/reports/T066c-qa.md`):
- **`compiler/elf/object.ax`**: Added `ElfNobitsSize { sec_id: SectionId, size: u64 }` and stored `nobits_sizes` inside `ElfReadInfo` (freed in `elf_read_info_free`), recording `sh_size_u64` for every `SHT_NOBITS` section during `elf_obj_read_from_buf_ext`. Added `elf_read_info_nobits_size` and `elf_obj_write_to_buf_full` (with `elf_obj_write_to_buf_ext` delegating to it), taking `max(elf_compute_bss_size(...), explicit_nobits_size)` when emitting `SHT_NOBITS` `sh_size`.
- **`tests/obj/elf_object/elf_obj_probe.ax.in`**: Updated `cmd_roundtrip` to pass `info.nobits_sizes` / `info.nobits_len` to `elf_obj_write_to_buf_full`.
- **`tests/obj/elf_object/elf_object_oracle.py`**:
  - Added regression assertion verifying that `readelf -S -W foreign_rt.o` preserves `.bss` `NOBITS` size `0x10` (`000010`) even though `gas_bss` has `st_size == 0`.
  - Tightened the `.axmeta` `sh_flags == 0` check to inspect `Elf64_Shdr.sh_flags` directly from binary bytes (resolving the non-blocking QA note).

### Round 1 Verification (in `build-snap-T066c/`)
- Snapshot refreshed: `taskctl.py snapshot T066c` (HEAD `5cd32b1`, bundles regenerated).
- `axtest.py obj/elf_object link/elf_image`: `TOTAL 4 PASS 4 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`).
- `axtest.py --smoke`: `TOTAL 59 PASS 59 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 1`, pre-existing unrelated smoke test).
- `python tools/archcheck.py`: `293 files scanned, 0 violations`.

## Files changed
- compiler/elf/object.ax
- compiler/elf/archive.ax
- tests/obj/elf_object/elf_obj_probe.ax.in
- tests/obj/elf_object/elf_object_oracle.py
- tests/obj/elf_object/elf_object.test

STATUS: COMPLETE round=1
