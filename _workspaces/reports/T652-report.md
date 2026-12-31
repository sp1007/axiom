# T652 report

## Summary
New E16.9 conformance suite in `tests/conformance/p16/e16_9_linux_x64_static/` certifying
SPEC-80 as amended by ADR-0068. Five `axtest` manifests, each an independent Python oracle
(clang for the C boundary, a from-the-gABI ELF parser for structure, the MIR interpreter
against native Linux, mutated foreign objects for rejections, P15 benchmarks for speed),
plus a standalone cross-host SHA-256 manifest script. The suite README maps every rule
`AXS-ELFS-001..062` to its test here or to the task/suite that delivers it.

Decisions taken (no open questions):
- Oracles are Python manifests, not `.ax` run tests, because the checks need clang, ELF
  parsing and byte comparison; programs under test are `programs/*.ax.in` fixtures.
- `skip-unless: runner linux` on every manifest: without a Linux runner (native or WSL)
  the suite skips and says so; a skip is never a pass. Missing `clang` fails the
  C-boundary oracle (ADR-0034), it does not skip.
- Measured deviations from SPEC-80 are printed as `FINDING` lines and recorded in the
  README rule map instead of being asserted away or silently passed (below).
- Benchmark timing has no limit (per scope); the Linux numbers are recorded in the
  README with the machine and the caveat that they are startup-dominated.

## Findings (deviations measured, not passes)
- AXS-ELFS-022: the relocatable `.o` names the read-only section `.rdata`, not `.rodata`
  (the executable image does use `.rodata`).
- AXS-ELFS-025: a source-level `@at` overlay becomes a `.bss` symbol plus hosted mapping
  metadata; there is no `SHN_ABS` symbol in the `.o`. Writer-level `SHN_ABS` is covered
  by `tests/obj/elf_object` (T066c). Hosted `@at` read/write works and is checked.
- AXS-ELFS-050: `@at` overlap is reported as `AX_UNSAFE_MISALIGNED_AT`, not
  `AX_LINK_AT_OVERLAP` / `AX_UNSAFE_AT_OVERLAP` (the message text is correct).
- AXS-ELFS-035: default artifact names apply to package builds; a single-file build
  without `-o` is refused by the driver ("build needs an output file (-o)").

## Not checked here (needs another host)
- Cross-host byte identity (AXS-ELFS-061): `host_independence.py` produces the manifest;
  it must be run on a Windows host from the same commit and compared. Not claimed.
- Windows benchmark leg (ADR-0068 D2): no Windows host in this run; Linux numbers are in
  the README. The P15 benchmarks finish in <1 ms, so the numbers are startup-dominated
  and do not by themselves compare register conventions.
- The oracles' Windows/WSL execution paths (`common.py`) were only executed on Linux.
- `readelf` cross-check prints NOT-CHECKED on hosts without binutils.

## Files changed
- tests/conformance/p16/e16_9_linux_x64_static/README.md
- tests/conformance/p16/e16_9_linux_x64_static/bench.py
- tests/conformance/p16/e16_9_linux_x64_static/bench.test
- tests/conformance/p16/e16_9_linux_x64_static/c_boundary.py
- tests/conformance/p16/e16_9_linux_x64_static/c_boundary.test
- tests/conformance/p16/e16_9_linux_x64_static/common.py
- tests/conformance/p16/e16_9_linux_x64_static/elf_structure.py
- tests/conformance/p16/e16_9_linux_x64_static/elf_structure.test
- tests/conformance/p16/e16_9_linux_x64_static/host_independence.py
- tests/conformance/p16/e16_9_linux_x64_static/interp_native.py
- tests/conformance/p16/e16_9_linux_x64_static/interp_native.test
- tests/conformance/p16/e16_9_linux_x64_static/programs/args_env.ax.in
- tests/conformance/p16/e16_9_linux_x64_static/programs/files_heap.ax.in
- tests/conformance/p16/e16_9_linux_x64_static/programs/hello_utf8.ax.in
- tests/conformance/p16/e16_9_linux_x64_static/programs/numeric.ax.in
- tests/conformance/p16/e16_9_linux_x64_static/programs/panic_case.ax.in
- tests/conformance/p16/e16_9_linux_x64_static/programs/threads.ax.in
- tests/conformance/p16/e16_9_linux_x64_static/rejections.py
- tests/conformance/p16/e16_9_linux_x64_static/rejections.test

## Tests
All in the snapshot `build-snap-T652` (HEAD + this change set), compiler built there
(seed → A → B → C, fixed point B == C). No compiler/std files changed, so no
`axiom0_parse_check` applies. No old tests, goldens, baselines or skip lists changed.

- `python3 tools/axtest.py --filter conformance/p16/e16_9_linux_x64_static
  --compiler build/axiomc2` — TOTAL 5 PASS 5 FAIL 0 SKIP 0, WEAK-NATIVE 0.
- Direct oracle runs (same snapshot compiler): c_boundary PASS 275 cases (136 matrix
  cases × -O0/-O1, incl. the win64 leg), elf_structure PASS 415 cases, interp_native
  PASS 38 cases, rejections PASS 102 cases, bench PASS (Linux leg, numbers in README).
- `python3 tools/archcheck.py` — 516 files, 0 violations.
- `python3 .claude/skills/axiom-tasks/scripts/reqcov.py --strict` — COVERAGE OK, exit 0.
- `python3 .claude/skills/axiom-tasks/scripts/harness_check.py` — exit 1 only for
  `core.hooksPath is '/dev/null'` (environment-forced in this VM, pre-existing, not a
  file in this change set); the settings.json guard-hook warning is the known optional one.
- `python3 tools/axtest.py --smoke --compiler build/axiomc2` — TOTAL 59 PASS 54 FAIL 0
  SKIP 5 (WEAK-NATIVE 1 is a pre-existing smoke pick, not this suite; the targeted run
  above is WEAK-NATIVE 0).
- `python3 .claude/skills/axiom-tasks/scripts/taskctl.py changes T652` — exit 0, stages
  exactly the report plus the 19 files above.

## Spec deviations
The four FINDINGs above. No code was changed to hide them; follow-up tasks for the
architect: rename `.rdata` → `.rodata` in ELF objects (or amend SPEC-80), decide the
source-level `@at` symbol form, rename the overlap diagnostic, and clarify AXS-ELFS-035
for single-file builds.

## Follow-ups
- Run `host_independence.py` and `bench.py` on a Windows host from the same commit and
  record the comparison (AXS-ELFS-061, ADR-0068 D2).
- The four findings above as small fix/spec tasks.

STATUS: COMPLETE round=0
