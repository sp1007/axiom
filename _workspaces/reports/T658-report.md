# T658 report — PIC/PIE codegen, GOT/PLT lowering, ELF dynamic sections & RELRO

## What was done
- `compiler/target/x64/pic/mod.ax` (new): symbol-kind → relocation choice
  (local/hidden `R_X86_64_PC32`, external/preemptible
  `R_X86_64_REX_GOTPCRELX` for addresses incl. function identity,
  `R_X86_64_PLT32` calls), byte emission for `lea`/`mov` RIP-relative,
  `call`/`jmp rel32`, TLS Initial-Exec (`R_X86_64_GOTTPOFF`) and
  General-Dynamic (`R_X86_64_TLSGD`, canonical 16-byte sequence),
  in-place `mov`→`lea` GOT relaxation with strict shape check, and
  range-checked `disp32`. Errors are codes, never silent fallbacks.
- `compiler/obj/elf_dyn/mod.ax` (new): deterministic builders for
  `.dynstr`, `.dynsym`, `.gnu.hash` (bloom/buckets/chains, unsorted
  input rejected), `.dynamic` (incl. Full-RELRO `DT_BIND_NOW`/`DF_1_NOW`
  and `DF_1_PIE`), `.rela.dyn`/`.rela.plt` records with RELATIVE-first
  count check for `DT_RELACOUNT`, textrel rejection, `.got`/`.got.plt`
  header, 16-byte `.plt` resolver/entry stubs, and `PT_GNU_RELRO`
  (page-boundary checked) / `PT_GNU_STACK` program headers.
- Tests: selfhost probes `qa_pic_encode` (encode) and `qa_elf_dyn`
  (obj) registered in their bundle generators; `tests/obj/elf_dyn`
  oracle builds a probe that emits a minimal `ET_DYN` image solely
  from the new builders and verifies it structurally plus with
  `readelf -d -r -s -l` (SONAME/NEEDED/BIND_NOW/JUMP_SLOT/GLOB_DAT/
  RELATIVE/GNU_RELRO/GNU_STACK). The oracle test is
  `skip-unless: runner linux` (readelf/host leg); no windows-only
  list changes, no golden/baseline/threshold changes, no old tests
  modified.
- Full `ET_DYN` linking stays out of scope (T659); the new modules are
  not yet wired into `compiler/obj/mod.ax` / `compiler/target/x64/mod.ax`
  facades (outside this task's paths), so no compiler module was added
  to the self-build bundle and `stage1_stubs.txt` is unchanged. No
  MIR/HIR shape change, so `tests/conformance/p15` was not required.

## Verification (snapshot build-snap-T658, Linux, -j2)
- Targeted `qa_elf_dyn qa_pic_encode obj/elf_dyn`: TOTAL 7 PASS 7
  FAIL 0 (interp/native/native-O1 probes + readelf oracle), using the
  main-tree `build/axiomc2` because the snapshot has no built compiler.
- Smoke: TOTAL 59 PASS 54 FAIL 0 SKIP 5 (windows-only, not PASS).
- archcheck: 523 files, 0 violations. `axiom0_parse_check --root
  build-snap-T658`: OK.
- Not verified: Windows leg of the oracle (skipped by design),
  full taskgate (QA), native execution of the emitted `.so`
  (linker/runtime is T659).

## Files changed
- compiler/obj/elf_dyn/mod.ax
- compiler/target/x64/pic/mod.ax
- tests/obj/elf_dyn/elf_dyn.test
- tests/obj/elf_dyn/elf_dyn_oracle.py
- tests/obj/elf_dyn/elf_dyn_probe.ax.in
- tests/selfhost/encode/gen_encode_tests.py
- tests/selfhost/encode/qa_pic_encode.ax.in
- tests/selfhost/obj/gen_obj_tests.py
- tests/selfhost/obj/qa_elf_dyn.ax.in
- .gitignore
- tests/selfhost/generated-files.txt


## Round 1 (fix QA FAIL round=0)
- Registered both new bundles in `.gitignore` and
  `tests/selfhost/generated-files.txt` (sorted, exact paths);
  harness_check is back to the 3 pre-existing problems.
- `gnu_hash_put` rejects non-power-of-two `bloom_size`
  (AXS-ELFD-026) with `ELFDYN_ERR_BAD_INPUT` before writing;
  probe case bloom_size=3 plus empty-buffer check.
- `textrel_check` also rejects GLOB_DAT/JUMP_SLOT (and TLS
  DTPMOD64/DTPOFF64/TPOFF64) into non-writable sections
  (AXS-ELFD-018); probe cases for exec (reject) and writable
  GOT (accept).
- `pic_relax_got_load_to_lea` requires `code_len >= 7` (the
  emitted GOT load length); probe case code_len=6 rejected with
  opcode byte untouched.
- Verification (snapshot build-snap-T658, Linux, -j2, main-tree
  build/axiomc2, absolute --std-root): targeted
  `qa_elf_dyn qa_pic_encode obj/elf_dyn` TOTAL 7 PASS 7 FAIL 0;
  smoke TOTAL 61 PASS 56 FAIL 0 SKIP 5 windows-only (not PASS),
  WEAK-NATIVE 1 in smoke pick (not a T658 test); archcheck 523
  files 0 violations; axiom0_parse_check OK; harness 3
  pre-existing problems only. Not verified: Windows leg of the
  elf_dyn oracle (linux-only by design), native execution of
  ET_DYN image (T659), full taskgate (QA).

STATUS: COMPLETE round=1
