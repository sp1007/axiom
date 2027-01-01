# T659 report — E16.2 ELF64 PIE/.so linker (round 3, QA FAIL fixes)

## Summary
Implemented the ET_DYN linker, driver wiring, std.sys.linux_dl and tests,
plus the three reviewer fixes. Round 2 registered compiler.obj.elf_dyn +
compiler.link.elf_dyn in FULL_MODULES, fixed the linux_dyn stdout
expectation, and re-recorded stage1_stubs.txt (4207 functions).
Round 3 fixes the three QA round-2 failures below.

## QA round-2 fixes
1. linux_c_abi expectations updated for T659 semantics:
   - ui/linux_c_abi: `--kind dll` on Linux is accepted and emits ET_DYN
     ELF (checked magic + e_type); `@link("c")` build accepted; `.so`
     input still refused with AX_TARGET_UNSUPPORTED_OP.
   - run/linux_c_abi/sysv_runtime: `@link` in a `--kind lib` archive is
     accepted, import deferred to the final link (dynamic mode records
     DT_NEEDED; static mode reports unresolved there).
2. TLS GD: qa_elf_dyn now exercises pic_emit_tls_gd_both (module
   compiler.target.x64.pic added to its bundle in gen_obj_tests.py):
   TLSGD at offset 4, PLT32 at offset 12 (+8), addends -4, 16 bytes.
   The legacy pic_emit_tls_gd wrapper still reports only TLSGD; its sole
   caller qa_pic_encode is outside T659 paths, so changing its signature
   needs a paths extension. It is now documented do-not-use for linking.
3. PIE --lazy-plt segfault: .got.plt shared the PT_GNU_RELRO page
   (RELRO 0x2000-0x3000, PLTGOT 0x2118), so the loader made it
   read-only and the lazy resolver faulted writing the resolved slot.
   Fix in compiler/link/elf_dyn: when lazy, .got.plt starts on the next
   page after RELRO (relro_end = got_plt_off, page-aligned). The
   linux_dyn oracle now also builds and runs a --lazy-plt PIE calling
   greet_mul/greet_add/puts as a regression test.

## Reviewer fixes (round 1)
1. textrel_check default-deny via textrel_check_sym (COPY/IRELATIVE/
   non-local PC32/unknown refused); qa_elf_dyn negative probes 47-52.
2. pic_emit_tls_gd_both reports TLSGD + PLT32 at call disp32 (+8).
3. elf_dyn probe .got/.got.plt pad order fixed; oracle FAILs on
   "readelf: Error".

## Implementation
- compiler/link/elf_dyn/mod.ax: elf_dyn_link — ET_DYN PIE/.so, PT_PHDR/
  INTERP/LOAD R/RX/RW/DYNAMIC/RELRO/GNU_STACK, .dynsym imports sorted +
  exports by gnu.hash bucket, RELATIVE/64/GLOB_DAT/JUMP_SLOT, PLT/GOT,
  full RELRO default, partial RELRO with .got.plt on its own page when
  lazy, DT_NEEDED/SONAME/FLAGS_1, section headers with shstrtab offsets
  by construction. .so exports defined globals minus runtime internals;
  import names strip the PE "<dll>$" mangling. TLS sections dropped,
  SECREL/ADDR32 relocs are errors (textrel).
- Driver: --pie/--lazy-plt opts; --kind dll allowed on Linux; -l<name>
  becomes DT_NEEDED (c/m/dl/pthread versioned sonames, else lib<name>.so);
  PIE gets hosted _start runtime; .so gets a __ax_panic_hook .data slot;
  @link declarations allowed on Linux (static mode reports unresolved).
- std/sys/linux_dl/mod.ax: RTLD_*, dlopen/dlsym/dlclose/dlerror/
  dl_iterate_phdr, DynLib handle.
- tests/run/linux_dyn: oracle + .test (skip-unless linux), eager + lazy.

## Verification (round 3, build-snap-T659, Linux -j2)
- build_axiomc --stage 2: FIXED-POINT (O1) OK sha256 a6d62d6c...
- Targeted `linux_dyn elf_dyn ui/linux_c_abi run/linux_c_abi/sysv_runtime`
  --no-cache: TOTAL 8 PASS 8 FAIL 0 SKIP 0, WEAK-NATIVE 0. The lazy PIE
  in the oracle runs (previously exit 139).
- Smoke: TOTAL 60 PASS 55 FAIL 0 SKIP 5 (windows-only, not PASS).
- archcheck: 530 files, 0 violations. axiom0_parse_check: OK.
- axiom0 build on the Windows bundle: attempted with the parse-check
  axiom0 (host stubs abort on Linux, rc=134, no output) — not a valid
  local proof; T564y used a real POSIX shim + reduced bundle. The
  snapshot also lacks the unlanded T564y annotations. New pointer
  bindings in round 3: none (u64 layout values only, annotated).
  Windows leg remains CI's to prove.
- Full taskgate is QA's; taskctl changes lists the files below.

## Not verified / limits
- DT_SONAME not emitted (soname passed null from build.ax); loader finds
  lib<name>.so by DT_NEEDED name. Versym/verneed/verdef, init/fini_array,
  static-pie, TLS GD wiring into codegen, inspect --emit=elf-dyn: not done.
- pic_emit_tls_gd wrapper still drops PLT32 (caller outside paths, above).
- `-lnosuchlibxyz` builds silently (QA note, not counted as failure).
- puts string argument not proven to print (Str literal not NUL-terminated);
  oracle prints via print() and only calls puts.

## Files changed

- compiler/link/elf_dyn/mod.ax
- compiler/obj/elf_dyn/mod.ax
- compiler/target/x64/pic/mod.ax
- compiler/driver/opts.ax
- compiler/driver/stages/build.ax
- compiler/driver/target_linux.ax
- std/sys/linux_dl/mod.ax
- tests/obj/elf_dyn/elf_dyn_oracle.py
- tests/obj/elf_dyn/elf_dyn_probe.ax.in
- tests/selfhost/obj/qa_elf_dyn.ax.in
- tests/selfhost/obj/gen_obj_tests.py
- tests/run/linux_dyn/linux_dyn.test
- tests/run/linux_dyn/linux_dyn_oracle.py
- tests/ui/linux_c_abi/linux_c_abi.py
- tests/run/linux_c_abi/sysv_runtime.py
- tests/selfhost/driver/gen_driver_tests.py
- tests/perf/memory/stage1_stubs.txt
- _workspaces/reports/T659-report.md

STATUS: COMPLETE round=3
