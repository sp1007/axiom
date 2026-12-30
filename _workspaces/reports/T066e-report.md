# T066e report


## What was implemented

1. **Windows COFF constructors refused** (`compiler/link/linker.ax`): the v2 loader, the v1 loader
   (including archive extraction in both, which now passes the real archive member name, long names
   included) refuse a loadable, non-empty `.ctors*`, `.dtors*`, `.CRT$XC/XI/XP/XT/XL*`, `.init_array*`,
   `.fini_array*`, `.preinit_array`, `.init` or `.fini` section with `AX_LINK_BAD_OBJECT` and the exact
   Linux message: ``object file `<name>` has the section `<sec>`: constructors and destructors of C code
   are not run; call the function from `main` ``. The streaming loader treats such a section as
   ineligible, so a >4 MiB object falls back to the v2 loader and is refused by name. The check is only
   in the loaders, never in archive collect, so an unused archive member with a constructor still links;
   `--kind lib` repackaging stays allowed (the wide-absolute check loads with an internal allow flag).
   Empty and non-loadable/discarded sections, and lookalike names (`.init_arrayfoo`, `.CRT$XZZ`), are
   accepted.
2. **Linux weak/common** (AXS-ELFS-036, GNU ld semantics): side-table state in `linker.ax`
   (`LxLinkState`, since `GlobalSymbol` in `pe.ax` is out of paths), the common list in
   `ElfReadInfo` (`compiler/elf/object.ax`), threaded through `target_linux.ax`. Strong beats weak,
   first weak wins, undefined weak resolves to address 0 and pulls no archive member, `SHN_COMMON`
   merges to max size/alignment and is allocated zeroed in `.bss` at finalize (after the runtime
   stubs), a real definition beats a common, a common beats a weak definition, a common pulls only a
   strong archive definition, an undefined strong reference pulls weak/common/strong archive
   definitions, and relocations against weak/common definitions bind by name so an internal getter
   sees the winner. Undefined-strong is seeded from the Axiom object's by-name relocations (plus `main`
   for a hosted image without `ax_main`). Weak/common definitions of runtime names do not keep the
   runtime stubs out. Common symbols are validated (non-local, alignment a power of two up to 8192,
   size 1..4294967295) with `AX_LINK_BAD_OBJECT` naming file and symbol.
3. **Relocation type 24**: the diagnostic names `R_X86_64_PC64` and advises removing
   `-fprofile-instr-generate` or `-fxray-instrument` (no longer `-mcmodel=small`); following the advice
   links and runs (tested).
4. **Loaded `SHT_NOTE` symbols**: `elf_obj_find_unsupported` refuses a relocation-referenced local/global
   symbol in a loaded `SHT_NOTE` section early, naming the symbol (or the section plus symbol index for
   a section symbol) and the file, `AX_LINK_BAD_OBJECT`. Unreferenced `.note.gnu.property` stays
   accepted (tested with `-fcf-protection=full`).
5. **AXS-ELFS-035 Linux default names**: object `<stem>.o`, library `lib<stem>.a`, archive members
   `<stem>.o` on Linux; Windows names unchanged. Round 1 (QA FAIL): `opts.ax` now carries
   `has_explicit_output`, set when `-o` is parsed, and `driver_output_path` returns an explicit `-o`
   exactly — `-o get.obj` / `-o get.lib` on Linux write those files, not `get.o` / `libget.a`.

## Tests added

- `tests/run/linux_c_abi/weak_common.py` (+ `.test`, `requires: wsl` like its neighbours): clang objects
  at `-O0`/`-O1`, Axiom at `-O0`/`-O1`, exact stdout values for strong>weak (both orders, internal
  getter), first weak wins, undefined weak = 0 with no archive pull, common merge size/alignment/zero/
  writable (both orders), common vs weak and vs strong (both orders), archive extraction rules
  (weak pulls nothing, common pulls only strong, undefined strong pulls weak/common), duplicate-strong
  and undefined-strong errors, reloc-24 diagnostics for `-fprofile-instr-generate` and
  `-fxray-instrument` with exact message text plus link-after-removal, `SHT_NOTE` symbol and
  section-symbol diagnostics with exact text, and hand-patched common validation (local, alignment 3,
  alignment 16384, size 0, size 4294967296). Core cases are also linked by GNU `ld` from the same
  objects and must print the same values.
- `tests/link/c_constructors/c_constructors.py` (+ `.test`): hand-crafted COFF objects for every
  constructor section name (exact message), empty/discarded/lookalike sections accepted, >4 MiB
  streaming-fallback refusal, unused archive member links, used member refused by member name (short
  and long names), `--kind lib` repackaging allowed, and real clang
  `--target=x86_64-windows-msvc` constructor/destructor (`.CRT$XCU`/`.CRT$XTX`) and
  `--target=x86_64-windows-gnu` constructor (`.ctors`) objects when clang is available.
- `tests/ui/linux_c_abi/output_names.py` (+ `.test`): Linux `<stem>` / `<stem>.o` / `lib<stem>.a` with
  `<stem>.o` members, explicit `-o custom.obj`, `-o get.obj` and `-o get.lib` honored exactly (round 1
  regression cases), Windows `<stem>.exe` / `<stem>.obj` / `<stem>.lib` with `<stem>.obj` members.

No old tests were changed; no skip-list, golden, baseline or threshold changes.

## Verification (Linux, python3, -j2)

- Round 1: snapshot refreshed, stage 3 built: `BUILD-AXIOMC OK`, fixed point
  `sha256(axiomc2_O1) == sha256(axiomc3_O1) == fbf5c07ff0d2bf72...` (8231008 bytes).
- Targeted axtest `linux_c_abi c_constructors`: TOTAL 13 PASS 13 FAIL 0 SKIP 0, WEAK-NATIVE 0.
- Smoke: TOTAL 56 PASS 51 FAIL 0 SKIP 5 (windows-only skips, not passes).
- `tools/archcheck.py`: 512 files scanned, 0 violations.
- `tools/axiom0_parse_check.py --root build-snap-T066e`: AXIOM0-PARSE OK.
- Windows byte-identity spot check: a representative program without C objects built with the HEAD
  compiler and with the snapshot compiler gives byte-identical `.exe`, `.obj` and `.lib`; the Linux
  executable is byte-identical too.
- Full taskgate was not run in impl (per AGENTS.md it belongs to QA in a clean snapshot).

## Unchecked

- Windows execution: the Windows exe is only linked on Linux, never run; no WSL run was made (this host
  is Linux, so the `requires: wsl` tests ran their ELF binaries directly). The Windows bootstrap leg
  (frozen axiom0 compiling the new compiler code) is covered only by `axiom0_parse_check`, not by a real
  Windows CI run.
- A weak common symbol is treated as a common (GNU ld/BFD is inconsistent here); not separately tested.
- An Axiom `ObjModel` section named like a constructor section is not checked on Windows (only COFF
  objects are); Axiom code has no constructor sections.

## Files changed

- compiler/elf/object.ax
- compiler/driver/target_linux.ax
- compiler/driver/stages/build.ax
- compiler/driver/opts.ax
- compiler/link/linker.ax
- tests/run/linux_c_abi/weak_common.py
- tests/run/linux_c_abi/weak_common.test
- tests/ui/linux_c_abi/output_names.py
- tests/ui/linux_c_abi/output_names.test
- tests/link/c_constructors/c_constructors.py
- tests/link/c_constructors/c_constructors.test

STATUS: COMPLETE round=1
