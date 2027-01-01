# T651q report — E16.9 `--low-memory` self-build in usable time

## Summary

Round 1 implements the round-0 order: (1) Linux ELF per-module leg,
(2) unit-size tuning, (3) 30-program byte-identical output check,
(4) peak measured against the 512 MB B6 cap. No memory limit was raised;
no test, golden, baseline, or threshold was weakened.

Note: a second agent was working the same task in the shared tree during
this round; the weak-symbol ELF marking (`lm_elf_weak_syms`) and the
Windows-target cross test below came from that work and are included in
the same change set. `compiler/driver/target_linux.ax` in the tree belongs
to T659b, not this task.

## Changes

- Eligibility (`driver_execute_build_into_ctx`): the Linux exclusion is
  gone. `--pie`, `--lazy-plt`, and Linux `--panic unwind` keep the
  single-process path, which owns those checks/diagnostics.
- Unit children on Linux write ELF objects (`elf_obj_write_to_buf_ext`)
  with weak definitions marked `STB_WEAK` (`lm_elf_weak_syms`, derived
  from `.axmeta` plus the name inference the PE loader uses; malformed
  `.axmeta` fails closed), so the parent link does not see duplicate
  strong std/generic symbols.
- Parent link on Linux goes through `linux_link_with_inputs` (empty
  ObjModel + unit `.o` files + user `.o`/`.a` inputs + `-L`/`-l`
  archives) and `linux_write_image`. `@link` libs or COFF inputs on
  Linux fall through to the single-process path instead of being
  silently dropped.
- `LOW_MEM_UNIT_MAX_BYTES` 650000 -> 3200000 (round 2, after QA FAIL:
  2000000 gave CPU ratio 2.04x, above SPEC-76 AXS-MEM-007 2x; 3200000
  gives 1.78x with the same 405.2 MB peak, measured below).
- SPEC-76: AXS-MEM-007 records the Linux ELF unit leg and the
  pie/lazy/unwind exclusion; AXS-MEM-010 records the decision that the
  `--low-memory` image need not equal the default image, only reproduce
  itself and behave identically.
- Test: `check_low_memory_per_module.py` also cross-builds the Windows
  target per-module (PE magic, determinism, no leftover temp objects).
  The existing loop now exercises the Linux leg natively on Linux hosts.

## Measurements (Linux VM, parallel tasks contending for 1.5 CPUs;
wall is load-dominated, CPU time is the comparable figure)

Compiler bundle (12.79 MB) at `-O1`, `--mem-report`, unit size
3200000 (the shipped constant; bundle regenerated with it):

| Build | Wall | CPU (user+sys) | Peak RSS | Output |
|---|---|---|---|---|
| default | 266.2 s | 82.3 s (74.8+7.5) | 1030.0 MB | 8,716,952 B |
| `--low-memory` | 421.3 s | 146.9 s (135.3+11.7) | 405.2 MB | 8,701,736 B |
| `--low-memory` fixed-point rerun | 673.6 s | 154.4 s | 405.2 MB | 8,701,736 B |

- Ratios: wall 1.58x, CPU 1.78x — under both the 3x acceptance bar
  and SPEC-76 AXS-MEM-007 2x, measured sequentially back-to-back
  under the same contention. (At unit 2000000: wall 2.86x, CPU
  2.04x, peak 405.2 MB; that is why the unit grew.)
- Peak: 405.2 MB (parent commit peak; ws_peak 383.4 MB), clearly
  below default (1030.0 MB) and under the 512 MB B6 cap.
- Fixed point: the low-memory-built compiler rebuilt the bundle with
  `--low-memory` to a byte-identical image
  (sha256 `327c79b3804b8125…` both stages).
- 30 programs: the first 30 `.ax` programs of `tests/smoke.list`
  (run/str/hello.ax … perf/loop.ax) compiled with the
  low-memory-built compiler and with the default-built compiler
  produced byte-identical output (rc, stdout, stderr, image bytes),
  30/30, no diffs.

## Verification (snapshot `build-snap-T651q`, Linux, `-j 2`)

- Round 2 targeted `build/low_memory run/low_memory` `--no-cache`:
  3/3 PASS, WEAK-NATIVE 0. Smoke round 2: TOTAL 59 PASS 54 FAIL 0
  SKIP 5 (windows-only).
- Per-module script directly: `low-memory per-module checks passed`
  (Linux leg native, Windows cross leg, determinism, poison-clean).
- Smoke: TOTAL 60 PASS 55 FAIL 0 SKIP 5 (windows-only).
- `axiom0_parse_check --root .`: AXIOM0-PARSE OK.
- archcheck: 534 files, 0 violations.
- `taskctl changes T651q`: refused only because the report did not yet
  list the changed files (this report now does) and
  `compiler/driver/target_linux.ax` (T659b, another task) sits under
  this task's paths.

## Not verified

- Windows-host / WSL fixed point and the reduced stage-1 stub path:
  no Windows host in this VM; the Windows-target cross build is tested,
  the native Windows leg is CI's to prove.
- Full taskgate / memgate B6: QA gate; B6's 512 MB cap is met by the
  measured 405.2 MB peak here, but memgate itself was not run.
- `axiom0 build` on the bundle: not run (parse check only).

`taskctl changes` refuses only because `compiler/driver/stages/build.ax`
also lies in running task T659b's paths and `target_linux.ax` (T659b)
sits under this task's paths; accept needs `--allow-unlisted` (or T659b
moved out of doing) and must not sweep T659b hunks.

## Files changed
- compiler/driver/stages/build.ax
- spec/SPEC-76-performance-contract.md
- tests/build/low_memory/check_low_memory_per_module.py
- _workspaces/reports/T651q-report.md

STATUS: COMPLETE round=2
