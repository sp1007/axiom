# T659c report — Linux `--low-memory` heap/TLS/extern

## Summary
- Weak symbols: `lm_elf_weak_syms` now marks `$`-clones, `prelude_loaded`,
  runtime `__ax_*` and the Linux std heap helpers weak by name, and reads
  `.axmeta` DEF entries through a hash table of *defined* globals. The old
  name lookup found an undefined symbol of the same name first, so weak
  std definitions (`__ax_host_heap_alloc`, `alloc_large`, `sys_is_error`)
  were never marked and collided across units. Strong `.axmeta` DEF
  entries are removed from the weak list, so two modules defining the
  same strong `@no_mangle` symbol still fail with
  `AX_LINK_DUPLICATE_SYMBOL` (tested).
- TLS: `lx_is_axiom_tls_symbol` accepts an undefined TLS reference from
  an object carrying `.axmeta` (another unit's definition carries the
  `.tls` data). The `.Lconst_<id>_<name>` definition keeping global
  linkage in TLS sections is the T659d hunk already in the shared
  `compiler/driver/stages/build.ax` working tree; it is required here.
- Extern: `linux_check_object` no longer reports a `KERNEL32.dll$<name>`
  reference as foreign when the HIR item is an `extern` definition with
  a body (in another unit).
- `LOW_MEM_UNIT_MAX_BYTES` comment now gives the shipped 3.2 MB numbers
  (405.2 MB peak, wall 1.58x / CPU 1.78x).
- T659b task file is back on the board (`_workspaces/tasks/doing/`).
- New test `tests/build/low_memory/low_memory_matrix.test` with the
  three-module Vec/TLS/extern fixture (Vec used in several modules)
  plus the duplicate-`@no_mangle` case, normal and `--low-memory`,
  -O0/-O1, Linux target.

## Verification (Linux, python3, -j 2)
- Before: `low_memory_matrix.py` 6 wrong (duplicate
  `__ax_host_heap_alloc`, TLS relocation 23, foreign `lm_entry`).
- After: `low_memory_matrix.py` **0 wrong**; new matrix script passes
  including duplicate-`@no_mangle` still erroring in both modes.
- Snapshot targeted `build/low_memory`: 3/3 PASS `--no-cache`,
  WEAK-NATIVE 0. Smoke: 53 PASS / 0 FAIL / 5 skip windows-only.
  archcheck: 534 files, 0 violations. `axiom0_parse_check` OK.
- A weak-everything variant was tried and rejected: it merged distinct
  private definitions and the resulting compiler crashed; the shipped
  name+`.axmeta` rule does not.

## Not verified / blocked
- Round 1: `id: build/low_memory/low_memory_matrix.test` added to
  `tests/ci-hosted-linux.list` (paths extended by architect).
  `ci_hosted.py --check` in the snapshot reports no problem for this
  id; its 7 problems are T659b's explicit ids (their ci_hosted.py
  platform rule is not in this snapshot) plus a recorded-duration
  note for e16_1 — not T659c.
- Round 1 self-build: snapshot stage-3 FIXED-POINT O1 OK
  (9c24f958...); official `build_axiomc.py --stage 3 --low-memory`
  FIXED-POINT O1 OK (ddbbfad5..., 8722528 bytes), stage-3 wall
  139.67s under heavy parallel load, peak 381.6 MB (< 512 MB cap).
  Targeted `build/low_memory` 3/3 PASS `--no-cache` WEAK-NATIVE 0
  after rebuilding the snapshot compiler (first run used a stale
  compiler and failed on alloc_large); smoke 53 PASS/0 FAIL/5 skip
  windows-only; archcheck 534 clean; axiom0_parse_check OK.
- Windows leg and `axiom0 build` on the bundle: CI decides.
- Shared files `compiler/driver/stages/build.ax` and
  `compiler/driver/target_linux.ax` also carry T659b/T659d WIP hunks;
  accept must not sweep them beyond the TLS-linkage hunk noted above.

## Files changed
- compiler/driver/stages/build.ax
- compiler/driver/target_linux.ax
- tests/ci-hosted-linux.list
- tests/build/low_memory/check_low_memory_matrix.py
- tests/build/low_memory/low_memory_matrix.test
- tests/build/low_memory/fixtures/matrix/axiom.toml
- tests/build/low_memory/fixtures/matrix/src/main.ax
- tests/build/low_memory/fixtures/matrix/src/other.ax
- tests/build/low_memory/fixtures/matrix/src/shape.ax
- _workspaces/reports/T659c-report.md

STATUS: COMPLETE round=1
