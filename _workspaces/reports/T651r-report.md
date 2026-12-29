# T651r report

## Summary
The per-task gate is green on Linux at HEAD. The simulated T534c gate (change set
`compiler/target/x64/frame.ax` + `compiler/driver/stages/objemit.ax`) went from exit 1
(408 total, 334 pass, 25 fail, 49 skip, 20 failures outside the baseline, memgate FAIL on
all 5 workloads, 5m27s) to **exit 0** in the snapshot `build-snap-T651r`
(378 total, 334 pass, 0 fail, 44 skip, BASELINE OK, archcheck clean, memgate PASS).
No affected-set derivation was shrunk: the same ids are derived, then whole-id
windows-only ids are not selected off Windows and `axiom0-internal` is excluded by
default off Windows (there is no axiom0 there, ADR-0068).

Design decisions (recorded here; no ADR file was created because `spec/decisions/` is
outside this task's `paths:` — the architect reviewer may ratify with an ADR):
- Linux RSS metric is `ws_peak` (VmHWM, true peak resident). On Linux `commit_peak` is
  VmPeak, the peak *virtual* size, which counts the 64 MB stack reserve that is never
  resident (hello: ws 6.6 MB, commit 74.3 MB). Windows keeps `max(ws, commit)`
  (ADR-0064 D1). Milestone caps are unchanged numbers on both platforms
  (REQ-OWNER-012 not weakened); `caps.json` states the linux-x86_64 caps explicitly.
- Baseline gains a platform dimension: shared `workloads` stays the Windows reference;
  `platforms.linux-x86_64.workloads` was recorded from a real Linux run
  (`memgate.py --corpus small --update-baseline`, compiler sha256 92ab59ebd4a8a605).
  A first platform recording is not a raise of the Windows numbers; afterwards the
  same ratchet (lower only, raise needs `--allow-raise ADR-NNNN`) applies inside the
  platform section. Deterministic numbers are recorded per platform too (b1 arenas
  140439 on Linux vs 134987 Windows reference: the Linux std provider modules).
- `taskgate.py` prints platform, baseline file, skipped count, the windows-only ids it
  did not select, and the exclude-requires values (marking the off-Windows default),
  in both the Markdown block and the JSON summary.

## Classification of the 20 ids
(a) windows-only, reason + lifting task in `tests/windows-only.list` (8 ids):
- `driver/build_emit_obj.test` (a) cross-link oracle links the COFF object with gcc and
  runs the PE; Linux host object is ELF, no ELF variant of the oracle yet.
- `driver/build_stack_reserve.test` (a) builds a Windows PE without
  `--target x86_64-windows`, reads stack reserve via `objdump -p`.
- `obj/elf_object/elf_object.test` (a) oracle written for a Windows host (`wsl.exe`
  for Linux tools, probe bundle links kernel32); needs a Linux-host oracle.
- `selfhost/driver/qa_driver_full_native.ax` (a, native/native-O1) bundle links
  kernel32 via `@link`, unsupported on x86_64-linux yet (T659); interp leg runs.
- `selfhost/driver/qa_driver_light.ax` (a, native/native-O1) same.
- `selfhost/encode/qa_encode_instructions_and_edges.ax` (a, native/native-O1) same.
- `selfhost/encode/qa_encode_relocs_and_frames.ax` (a, native/native-O1) same.
- `selfhost/isel/qa_isel_all.ax` (a, native/native-O1) same.

(c) real Linux tool defect, fixed here in `tools/taskgate.py` (12 ids): all carry
`requires: axiom0-internal` and execute C-driver binaries from the axiom0 CMake build,
which does not exist off Windows. The gate compiler is axiomc2, so taskgate now
excludes `axiom0-internal` by default off Windows (the QA command already passes it by
hand on Windows); Windows behaviour is unchanged.
- `encode/encode.test` (c)
- `mc/frame/cdriver_probe.test` (c)
- `mc/frame/cdriver_probe_edge.test` (c)
- `mc/frame/cdriver_verify_align.test` (c)
- `mc/frame/cdriver_verify_framesize.test` (c)
- `mc/frame/cdriver_verify_operand.test` (c)
- `mc/frame/cdriver_verify_regclass.test` (c)
- `mc/frame/cdriver_verify_shadow.test` (c)
- `mc/isel/cdriver_abi.test` (c)
- `mc/isel/cdriver_abi_edge.test` (c)
- `mc/isel/cdriver_abi_qa.test` (c)
- `mc/isel/cdriver_abi_qa2.test` (c)

(b) none: no id could simply gain `--target x86_64-windows` inside this task's paths
(the two driver oracles that could are outside `paths:`; their windows-only entries
name that follow-up).

Memgate: all 5 workloads PASS on Linux against the recorded linux-x86_64 baseline and
the unchanged M2 caps (b1 rss 6.5/6.6 <= 32, b2 25.8 <= 64, b3 51.5 <= 128,
b4 47.3 <= 192). No baseline entry was admitted or widened; `_workspaces/baseline-failures.txt`
is untouched.

## Files changed
- tools/memgate.py
- tools/taskgate.py
- tools/tests/memgate/test_memgate.py
- tools/tests/taskgate/test_taskgate.py
- tests/windows-only.list
- tests/perf/memory/baseline.json
- tests/perf/memory/caps.json

## Tests
All in the snapshot `build-snap-T651r` (HEAD cb99adca + this change set) unless noted;
the snapshot has no `build/axiomc2`, so `--compiler ~/workspace/axiom/build/axiomc2`
(the fixed-point build of the main tree) was passed where the gate allows it.
- Simulated T534c gate: `python3 tools/taskgate.py --task T534c --changed @/tmp/t534c-changed.txt -j 2 --compiler ~/workspace/axiom/build/axiomc2`
  -> exit 0, 2m37s (cached; first run 3m47s had one interp failure of
  `selfhost/driver/qa_driver_light.ax` under parallel load from a concurrent
  harness_check run by the same agent; the id passes alone and in the clean rerun).
  TOTAL 378 PASS 334 FAIL 0 SKIP 44, BASELINE OK, archcheck clean, MEMGATE PASS.
  Summary line shows platform `linux-x86_64`, baseline file, 44 skipped,
  30 windows-only ids not selected, exclude-requires axiom0-internal (defaulted).
- Smoke: `python3 tools/axtest.py --smoke -j 2 --compiler ~/workspace/axiom/build/axiomc2`
  -> TOTAL 61 PASS 56 FAIL 0 SKIP 5 (windows-only).
- Memgate: `python3 tools/memgate.py --corpus small --compiler build/axiomc2`
  (main tree) -> MEMGATE PASS, platform linux-x86_64; `--update-baseline` recorded
  the 15 Linux numbers first.
- Tool self-tests: `tools/tests/memgate/run_selftests.py` 70 tests OK (new:
  Linux RSS metric, platform baseline override, first recording not a raise,
  ratchet refusal without ADR, platform caps, shipped Linux caps == Windows caps);
  `tools/tests/taskgate/run_selftests.py` 59 tests OK (new: whole-id windows-only
  exclusion off Windows only, mode patterns keep the id, axiom0-internal default).
- `harness_check.py` exit 0 (HARNESS OK), `reqcov.py --strict` exit 0 (COVERAGE OK),
  `tools/archcheck.py` clean (296 files, 0 violations).

## Spec deviations
none. Windows behaviour: shared baseline/caps numbers untouched, taskgate exclusion
and the axiom0-internal default apply only off Windows, memgate Windows metric
unchanged; to be proven by both CI jobs after push.

## Follow-ups
- Architect: ratify the per-platform RSS metric/baseline with an ADR if desired
  (outside this task's paths).
- ELF cross-link oracle for `driver/build_emit_obj.test`; `--target x86_64-windows`
  in `tests/driver/build_stack_reserve.py`; Linux-host oracle for
  `obj/elf_object/elf_object.test` (all named in their windows-only entries).
- T659 (`@link`/DT_NEEDED on ELF) lifts the five selfhost native entries.

STATUS: COMPLETE round=0
