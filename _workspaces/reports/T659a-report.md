# T659a report — PIE/shared-object review fixes (priority 0, round 0)

## What was wrong and the fix
1. **Lost libc output**: `_start` ended in `exit_group`, so buffered `puts`
   output vanished when stdout was a pipe. When libc is linked (`-lc`
   resolved to a real `libc.so.6`), `_start` now leaves through libc
   `exit` (flush + atexit): `elf_emit_hosted_runtime_libc` in
   `compiler/elf/start.ax` patches the `_start` tail to
   `mov edi, eax ; call exit ; ud2` with a REL32 reloc to `exit`.
2. **Unchecked imports**: the driver now reads the `.dynsym` (name, STT
   type, size) of every DT_NEEDED library and passes it to the ET_DYN
   linker; a PIE import none of them defines is
   `AX_LINK_UNDEFINED_SYMBOL` at build time (linker-defined names such as
   `_end` excepted).
3. **`-l` never looked up**: `-l<name>` is resolved against real files —
   in each `-L` dir `lib<name>.so` first, then `lib<name>.a` (archive
   linked statically, no DT_NEEDED); system libraries (`c`, `m`, `dl`,
   `pthread`) and otherwise-unfound names are also searched in the usual
   system directories under their soname / `lib<name>.so`. DT_NEEDED uses
   the file's own DT_SONAME when present. Nothing found is
   `AX_LINK_LIBRARY_NOT_FOUND` naming the library. Mangled `@link` names
   (`st$st_add`) seed and alias to the plain archive/C-object definition,
   so archive members are extracted and resolve locally.
4. **Data symbols**: a relative reference to imported data no longer goes
   to the PLT entry. `lea` is rewritten to a GOT load (address); other
   forms get a copy slot on its own writable page plus `R_X86_64_COPY`
   (size from `.dynsym`, >4096 refused with a named error), as GNU ld
   does. Import `.dynsym` entries carry the real STT type; copy symbols
   are defined at their slot.
5. **Exports**: the `@export` list is read from the object's `.drectve`
   before the Linux load path strips it and passed to the linker; when
   known, only those globals are exported (PIE and shared object alike).
6. **TLS**: the SECREL refusal names the `@thread_local` variable (found
   via the global at the reloc's section+offset) and says to make it a
   plain static or build a static executable.

## Oracles
- `linux_dyn_oracle.py`: distinct `puts`/`print` texts, whole stdout
  compared through a pipe (`from-printfrom-puts\n`: print is a direct
  write, puts flushes at libc exit), eager and lazy; non-exported
  function absent from `.dynsym`; typo `greet_ad` and `-lnosuchxyz` are
  build errors naming the symbol/library; archive-only `-lst` links
  statically (no `libst.so` DT_NEEDED) and runs; data symbol through a
  non-PIC C object (`greet_value` in a gcc `.so`) reads 42 via copy reloc.
  `readelf: Error` remains a failure.
- Conformance `e16_2_linux_elf_dyn`: same distinct texts and exact stdout
  in `common.py`/`pie_structure`/`binding_policy`/`shared_object`;
  `libc_interop` exact stdout `interop-oklibc-ok\n`; hidden-symbol
  FINDINGs in `shared_object` are now hard checks.

## Fail-before evidence (baseline compiler, snapshot at HEAD)
- New oracle: `FAIL: run PIE rc=0 stdout='from-print'` (puts lost).
- Typo build `greet_ad` rc=0; `-lnosuchxyz` rc=0.
- `readelf --dyn-syms` of baseline `libgreet.so` listed
  `greet_not_exported` as GLOBAL DEFAULT.

## Verification (snapshot build-snap-T659a, Linux, -j2)
- `axiom0_parse_check --root build-snap-T659a`: AXIOM0-PARSE OK.
- Stage-2 build: FIXED-POINT (O1) OK sha256=c0f7aa0baf49bf4b (8696040 bytes).
- Targeted `axtest -j 2 --no-cache linux_dyn e16_2_linux_elf_dyn`:
  TOTAL 5 PASS 5 FAIL 0 SKIP 0, WEAK-NATIVE 0.
- Smoke `axtest -j 2 --smoke`: TOTAL 57 PASS 52 FAIL 0 SKIP 5
  (windows-only), WEAK-NATIVE 1.
- `archcheck.py`: 534 files, 0 violations.
- Manual TLS PIE build: refused naming `counter` and the remedy.

## Not verified / limits
- Windows leg and `axiom0 build` on the Windows bundle: CI decides
  (parse check only here).
- Cross-building a PIE with `-lc` from a host without the Linux system
  libraries now needs the library reachable via `-L` (sysroot) or the
  system directories; otherwise it is a library-not-found error, by
  design (point 3).
- Copy-reloc identity: a symbol referenced both by `lea` (real address
  via GOT) and by value (copy slot) has two addresses, as with GNU ld.
- DT_SONAME still absent in Axiom-built `.so` and no R_X86_64_RELATIVE
  without internal pointer data: pre-existing FINDINGs in the
  conformance suite, outside this task's points.

## Files changed
- compiler/link/elf_dyn/mod.ax
- compiler/driver/target_linux.ax
- compiler/elf/start.ax
- tests/run/linux_dyn/linux_dyn_oracle.py
- tests/conformance/p16/e16_2_linux_elf_dyn/common.py
- tests/conformance/p16/e16_2_linux_elf_dyn/shared_object.py
- tests/conformance/p16/e16_2_linux_elf_dyn/libc_interop.py
- tests/conformance/p16/e16_2_linux_elf_dyn/binding_policy.py
- tests/conformance/p16/e16_2_linux_elf_dyn/pie_structure.py
- _workspaces/reports/T659a-report.md

STATUS: COMPLETE round=0
