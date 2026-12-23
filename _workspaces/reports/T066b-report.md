# T066b report

## Summary

New module `compiler/elf`: a static Linux x86-64 executable writer over the `LinkerContext` of `compiler/link`, plus
`_start` and the runtime stubs. Nothing in the driver imports it yet (T651b). `compiler/link` and `compiler/obj` are
not edited; only their public functions are used.

- `image.ax`: `elf_link_to_buf(ctx, opts, out, diag)` and `elf_write_image(buf, path, len)`. `Ehdr | Phdr[] | .text |
  .rodata | .data | .symtab | .strtab | .shstrtab | Shdr[]`; up to three `PT_LOAD` (RX, R, RW) at 0x400000 plus a
  non-executable `PT_GNU_STACK`; file-backed bytes have `vaddr = 0x400000 + offset`; `.pdata`, `.xdata`, linker notes
  and compiler metadata are dropped with their relocations; relocations are applied by `linker_apply_relocations`;
  symbols are sorted by name. Optional `--gc-sections` over subdivided sections (AXS-ELFS-037).
- `start.ax`: `_start` and the stubs as byte tables with the assembly in comments; `tests/link/elf_image/elf_stubs.s`
  is the GNU `as` source and the oracle compares it with the bytes in the image.

### Decisions
- Entry: a null `ctx.entry_name` is hosted (`_start` and stubs added); otherwise `e_entry` is that symbol and nothing
  is added, as in the PE linker.
- SIGPIPE: `_start` sets it to ignored (`rt_sigaction`, `SIG_IGN`) before anything else runs. SPEC-80 does not name
  the signal; AXS-ELFS-055 asks for the output and exit code of the PE stubs and Windows has no SIGPIPE, so a write to a
  closed pipe must return an error for the print stubs too, not only for `std` `write` (ADR-0068 D4). The disposition
  is inherited by child processes across `execve`; a provider that starts processes (T651e) may restore the default.
- Default stack reserve 1 MiB (`PE_DEFAULT_STACK_RESERVE`, "the same default as on Windows"), rounded up to a page,
  plus the guard page.
- The panic hook slot, setter stub and hooked `axiom_panic` are always present in a hosted image (the PE linker adds
  them only when the setter is used); one stub instead of two.
- `compiler/diag/code.ax` has no `AX_TARGET_UNSUPPORTED_OP` (T651b owns that file). `.tls` sections, pinned
  (`@at`) sections (AXS-ELFS-038 is not in this task's scope) and writable+executable sections are rejected with
  `AX_LINK_BAD_OBJECT` and a text that names the feature.
- Absolute symbols: `linker_apply_relocations` writes relocations against them without a range check (a REL32 to a
  far absolute address is truncated). `image.ax` checks those first and reports `AX_LINK_RELOC_OUT_OF_RANGE`.

### Not done
- Mode 0755 on a Linux host (scope bullet "Writing the file"): no `std.core.host` function can set a file mode or tell
  the host system, and AXS-ELFS-060 forbids a direct OS declaration in the compiler. `elf_write_image` writes the same
  bytes on every host and leaves the mode to the provider's `open` (0666 per AXS-ELFS-043), so on a Linux host the
  output needs `chmod +x` until a host function exists.

## Contract with T651/T651b

T651 (std):
- `_start` stores the initial `rsp` into every defined global named `__ax_linux_stack0` or
  `__ax_static_<digits>___ax_linux_stack0`, so a plain `static mut __ax_linux_stack0: usize = 0` works, with or without
  `@no_mangle`. `argc` is at that address, `argv` follows. When no such symbol is linked (a program that reads no
  argument or environment variable) the store is simply omitted; that is not an error.
- SIGPIPE is already ignored by `_start` (the lazy `ignore_sigpipe` of `std/sys/linux/io.ax` is then redundant but
  harmless).
- Providers must not define `_start`. A provider that defines `axiom_panic`, `__ax_host_print`, `__ax_host_print_int`,
  `__ax_panic_hook` or `__ax_panic_hook_set` replaces the stub.
- The panic hook is called with the Axiom convention (`rcx` = message, `rdx` = length). If T066 makes
  `extern "C"` hook functions SysV on Linux, the stub or the hook type must change with it.

T651b (driver):
- Load all objects with `linker_load_coff_object` / `linker_load_objmodel*`, then call `elf_link_to_buf`. Do not call
  the PE stub, import or TLS steps. The call consumes `ctx` (stubs appended, relocations filtered and patched).
- Set `ctx.entry_name` for freestanding; `opts.stack_reserve` = `--stack-reserve` (0 = default); `opts.gc_sections` and
  `opts.gc_roots` for `--gc-sections` with `@export` / `@used` names.
- `_start` calls `ax_main` (SPEC-80 AXS-ELFS-033), or `main` when there is no `ax_main`. Objects of the HEAD compiler
  define both names at the same offset.
- A freestanding image gets no stubs: an object whose checked arithmetic calls `axiom_panic` needs the program or the
  driver to provide it.
- `--emit=obj` objects do not carry the `__ax_host_*` providers; T651b has to add `std.sys.linux` to the program.

For the architect:
- A host function to set the executable bit (T651e or T651f) and its use after `elf_write_image`.
- Range check of relocations against absolute symbols in `compiler/link` (the PE path has the same truncation).

## Files changed
- compiler/elf/mod.ax
- compiler/elf/image.ax
- compiler/elf/start.ax
- compiler/README.md
- tests/link/elf_image/elf_image.test
- tests/link/elf_image/elf_image_oracle.py
- tests/link/elf_image/elf_probe.ax.in
- tests/link/elf_image/elf_stubs.s
- tests/link/elf_image/programs/freestanding.ax
- tests/link/elf_image/programs/gc.ax
- tests/link/elf_image/programs/hook.ax
- tests/link/elf_image/programs/panic.ax
- tests/link/elf_image/programs/run_lib.ax
- tests/link/elf_image/programs/run_main.ax
- tests/link/elf_image/programs/undefined.ax
- tests/link/elf_image/programs/sections_kept.ax
- tests/link/elf_image/programs/dropped_data.ax
- tests/link/elf_image/programs/dropped_suffix.ax
- tests/link/elf_image/programs/dropped_entry.ax
- tests/link/elf_image/programs/stacks_main.ax
- tests/link/elf_image/programs/stacks_lib.ax
- tests/link/elf_image/qa_sections.test
- tests/link/elf_image/qa_bounds.test
- tests/link/elf_image/qa/qa_oracle.py
- tests/link/elf_image/qa/elf_probe.ax.in
- tests/link/elf_image/qa/sections.ax

## Tests
WSL Ubuntu, GNU `as`, `readelf` present, so no part was skipped.

- `python tools/build_axiomc.py --out build-snap-T066b/build`: fixed point B == C, stage-0 smoke parity OK (the
  compiler is unchanged by this task; nothing imports `compiler.elf` yet).
- `python tools/axtest.py --compiler build/axiomc.exe -j 2 --no-cache link/elf_image` in the snapshot: 1 PASS, 0 FAIL.
  It covers: run in WSL with exact stdout/exit code (UTF-8 greeting, 7 arguments, `.data`/`.bss`, `__ax_linux_stack0`,
  more than 22 MiB of stack, integer printing), one object = two objects = reversed order, closed stdout, panic text
  equal to the Windows build (exit 101), panic hook, `--gc-sections`, stack mapping failure, freestanding entry
  (structure only), determinism, structure checks, `readelf -hlSs` without warnings, stubs equal to GNU `as`; negative:
  undefined symbol, duplicate symbol, relocation out of range.
- The probe bundle also builds with `axiom0` (the new modules stay in the axiom0 subset) with no error and no warning
  in `compiler/elf`; its image was byte-identical to the one from the `axiomc`-built probe.
- `python tools/archcheck.py`: 279 files, 0 violations.
- Not run: the full task gate (affected and smoke sets) is left to QA.

## Fix round 1

F1 (sections dropped or rejected by name prefix), `compiler/elf/image.ax`:

- A section is dropped only when its name is exactly `.pdata`, `.xdata`, `.drectve`, `.axmeta`, `.axmir` or
  `.axlto`, when it starts with `.pdata$` / `.xdata$` (the per-symbol forms of `compiler/link/gc/mod.ax`), or when its
  characteristics say it is not loaded (LNK_INFO, LNK_REMOVE, MEM_DISCARDABLE). `.debug*` is no longer matched by name.
- TLS is rejected for exactly `.tls` or the prefix `.tls$`.
- Second barrier: a relocation of a loaded section (including those of `_start`) whose target lies in a dropped
  section, and an entry point in a dropped section, are `AX_LINK_BAD_OBJECT` errors that name the symbol and the
  section; a local symbol without a global name is reported as "a local symbol". No file is written.
- The other name-prefix match in `compiler/elf` is `elf_is_subdivided` (`.text.` etc., AXS-ELFS-037). It only selects
  `--gc-sections` candidates, which are removed when nothing references them, so it cannot give a wrong address.

N1: `_start` now stores into every definition of `__ax_linux_stack0` (one store per match), so the statement in
"Contract with T651/T651b" is true and two definitions both work.

Tests added to `link/elf_image` (main oracle): user sections that only resemble the dropped names are loaded and print
their values; references to `.pdata`, to `.pdata$mine` and an `@entry` in `.xdata` fail with no file; two
`__ax_linux_stack0` definitions both receive the stack pointer. QA's `qa_sections.test`, `qa_bounds.test` and `qa/`
files are unchanged and pass.

For the architect (`compiler/link`, not edited): `compiler/link/pe.ax` `linker_get_or_create_section_full`
(lines 1110-1125) merges every name starting `.debug`, and every name containing `$`, by its first 8 bytes, so
distinct user sections such as `.debug_table` and `.debug_tabs` share one output section. `pe.ax` line 1012 folds
`.tls$...` into `.tls`, which is intended. Also observed: with `--gc-sections`, relocations out of dropped sections
(such as `.pdata`) still keep their targets alive in `elf_gc`; this only keeps more than necessary.

Checks of this round (snapshot refreshed on HEAD 1854dbb; no compiler or std commit since the compiler under test,
`build/axiomc2.exe`, was built):

- `link/elf_image`: TOTAL 3 PASS 3 FAIL 0.
- `tools/taskgate.py --task T066b ... -j 2 --extra`: TOTAL 63 PASS 63 FAIL 0 SKIP 0, BASELINE OK, WEAK-NATIVE 0,
  memgate PASS, smoke-check OK.
- `tools/archcheck.py`: 279 files, 0 violations. `axiom0` builds the probe bundle.

STATUS: COMPLETE round=1
