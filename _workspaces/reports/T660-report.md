# T660 report — E16.2 Linux ELF dynamic conformance suite

Created `tests/conformance/p16/e16_2_linux_elf_dyn` with four oracles
(`pie_structure`, `shared_object`, `libc_interop`, `binding_policy`),
shared `common.py`, manifests and README. Oracles build real PIE/.so
artifacts, parse ELF64 headers/dynamic tags directly, cross-check with
readelf (any `readelf: Error`/Warning is FAIL), and run the programs:
Axiom PIE -> Axiom .so, dlopen/dlsym via `std.sys.linux_dl`, gcc C host
-> Axiom .so, Axiom PIE -> gcc C .so + libc (puts, qsort callback,
errno), eager BIND_NOW/full RELRO vs `--lazy-plt`.

## Verification (snapshot build-snap-T660, Linux, -j2)
- Targeted: `axtest --filter conformance/p16/e16_2_linux_elf_dyn --no-cache`
  TOTAL 4 PASS 4 FAIL 0 SKIP 0, WEAK-NATIVE 0.
- Smoke: TOTAL 60 PASS 55 FAIL 0 SKIP 5 (windows-only).
- `axiom0_parse_check --root build-snap-T660`: AXIOM0-PARSE OK.
- Snapshot compiler: stage-2 O1 built in snapshot (stage-3 leg timed
  out under parallel load; stage-2 binary used as {compiler}).

## FINDINGs (measured deviations, compiler fixes out of scope T658/T659)
- `DT_SONAME` absent in Axiom .so (AXS-ELFD-004).
- Internal (non-@export) symbol exported `GLOBAL DEFAULT`, not
  `STV_HIDDEN`; dlopen resolves it.
- No `R_X86_64_RELATIVE` in a PIE without internal pointer data.
- DF_1_PIE and BIND_NOW checks passed (no finding printed).

## Not verified
- Windows-host/WSL oracle execution; full taskgate/memgate (QA);
  GNU versioning tables, .init_array, static-PIE, TLS-GD (not in T659).

## Files changed
- tests/conformance/p16/e16_2_linux_elf_dyn/README.md
- tests/conformance/p16/e16_2_linux_elf_dyn/binding_policy.py
- tests/conformance/p16/e16_2_linux_elf_dyn/binding_policy.test
- tests/conformance/p16/e16_2_linux_elf_dyn/common.py
- tests/conformance/p16/e16_2_linux_elf_dyn/libc_interop.py
- tests/conformance/p16/e16_2_linux_elf_dyn/libc_interop.test
- tests/conformance/p16/e16_2_linux_elf_dyn/pie_structure.py
- tests/conformance/p16/e16_2_linux_elf_dyn/pie_structure.test
- tests/conformance/p16/e16_2_linux_elf_dyn/shared_object.py
- tests/conformance/p16/e16_2_linux_elf_dyn/shared_object.test

STATUS: COMPLETE round=0
