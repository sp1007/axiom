# T659a QA — round 0

Snapshot `build-snap-T659a`, Linux, `-j 2`.

## Gate
- Targeted `linux_dyn e16_2_linux_elf_dyn --no-cache`: TOTAL 5 PASS 5 FAIL 0 SKIP 0, WEAK-NATIVE 0.
- Taskgate: first run exit 1 — `run/linux_dyn/linux_dyn.test` hit its 10 s
  timeout under parallel load (other agents building); rerun targeted
  `--no-cache` PASS, full taskgate rerun exit 0: TOTAL 329 PASS 279 FAIL 0
  SKIP 50, memgate PASS 5 workloads, archcheck clean.
- Smoke: TOTAL 59 PASS 54 FAIL 0 SKIP 5 (windows-only).
- Archcheck: 534 files, 0 violations. `axiom0_parse_check --root .`: OK.
- `taskctl changes T659a`: exit 0, exactly the report's 10 files.
- Harness: 12 problems, all pre-existing/other tasks (T559y/z, T564y/z,
  T663z front-matter, hooksPath), none T659a.

## Adversarial (own probes, snapshot compiler)
- PIE `-lc` with distinct `puts`/`print` texts through a pipe:
  `pipe-printpipe-puts` complete, exit code 7 preserved.
- Typo `putz`: build error `AX_LINK_UNDEFINED_SYMBOL: putz`.
- `-lnosuchxyz`: build error `AX_LINK_LIBRARY_NOT_FOUND` naming the library.
- Data symbol: oracle's non-PIC C-object `greet_value` copy-reloc case
  passes in targeted run; direct `environ` static is refused by the
  concurrency checker (`AX_CONC_UNSYNC_STATIC`), correct semantics.
- Non-exported symbol absent from `.dynsym`, archive-only `-lst`, lazy/eager
  exact stdout: covered by targeted oracles, PASS.

## Mutation
- Oracle expectation `from-printfrom-puts` → `from-printfrom-PUTS`:
  `linux_dyn` FAIL 1/1; restored byte-identical (`cmp` clean).

## Not verified
- Windows leg and `axiom0 build` on the Windows bundle (CI decides).
- DT_SONAME absence / no R_X86_64_RELATIVE without internal pointer data:
  pre-existing FINDINGs, outside this task.

VERDICT: PASS round=0
