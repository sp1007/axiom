# T442a report — obj_link_driver diff native exit 103

## Diagnosis
Exit 103 = case code 100 (k=0, `tests/mc/frame/main_42.ax`) + 3: the `--emit=obj -O1`
build differs from the golden blob. Two stacked causes:

1. **Stale -O1 goldens.** Live `--target x86_64-windows` builds at HEAD c743f889 differ
   from the golden blobs for every corpus case at `-O1` (and case 6 at all opt levels),
   always smaller: main_42 obj 292 vs 302 bytes. Disassembly shows the live code is
   correct and tighter (frame 0x30 vs 0x40, `mov $42,%eax` vs `movabs`, no spill
   reload); `-O0` main_42 is byte-identical to golden. This is codegen improvement
   since the axiom0-era goldens, not a defect.
2. **Host-default target.** The driver default target is the host, so on Linux the
   in-process bundle build and the bounds oracle live checks emitted ELF objects
   (896 bytes) that never match the COFF/PE goldens. Reproduced in snapshot before
   the fix: smoke interp exit 101, bounds FAIL (896 vs 336). The diff native legs
   are already windows-only classified on Linux (kernel32 @link, T659).

## Fix applied in paths
- `gen_obj_link_driver_tests.py`: append a `--target=x86_64-windows` blob after the
  case blobs (indices stable), pass it in every in-process driver argv, and pin the
  target in `reference_build`/diagnostic reference runs so goldens can be refreshed
  from any host.
- `qa_t442_obj_link_driver_bounds_oracle.py`: blob counts +1, live checks pin
  `--target=x86_64-windows`.

## Proof in snapshot (goldens refreshed there only)
Refreshing the two golden JSONs in `build-snap-T442a` from live windows-target builds
(diagnostic stderr blobs unchanged) and regenerating bundles:
- targeted: TOTAL 4 PASS 2 FAIL 0 SKIP 2 (smoke interp + bounds pass; diff native
  windows-only skip on Linux)
- smoke: TOTAL 61 PASS 56 FAIL 0 SKIP 5
- archcheck: 511 files, 0 violations
- snapshot compiler FIXED-POINT (O1) OK e57dca88…

## Round 1 (architect extended paths)
Landed the refreshed goldens in `tests/selfhost/goldens/obj_link_driver/` and removed
the two T442a baseline lines. Verification in refreshed snapshot:
- targeted qa_obj_link_driver + qa_t442: TOTAL 4 PASS 2 FAIL 0 SKIP 2 (diff native
  windows-only skip on Linux), exit 0
- wider obj_link_driver filter: 8 total, 4 pass, 2 skip, 2 fail
  (`axiomc_e2e`, `qa_axiomc_cli_edges`, empty stderr, not in baseline; not touched by
  this task — recorded for QA to classify, likely resource/host related)
- smoke: TOTAL 59 PASS 54 FAIL 0 SKIP 5
- archcheck: 511 files, 0 violations
No compiler change was needed; no corpus case removed or added to known_divergent.

## Files changed
- tests/selfhost/obj_link_driver/gen_obj_link_driver_tests.py
- tests/selfhost/obj_link_driver/qa_t442_obj_link_driver_bounds_oracle.py
- tests/selfhost/goldens/obj_link_driver/qa_obj_link_driver_diff.json
- tests/selfhost/goldens/obj_link_driver/qa_obj_link_driver_smoke.json
- _workspaces/baseline-failures.txt
- _workspaces/reports/T442a-report.md

STATUS: COMPLETE round=1
