# T790 report

## Summary
Certified the final ADR-0064 D2 budgets with fresh measurements (three runs each): B1–B7 are all within their M2 caps.
Worst RSS per budget: hello 11.5/32 MB, json_fmt 38.8/64, intrinsic_ops 59.0/128, gen_large 60.6/192, self-build
909.7/1024 (910.1 in the build log), self-build `--low-memory` 307.1/512, 300 MiB link 325.3/372. B6 wall time is
1.82 × default by medians (cap 2 ×). M2 is now active in `caps.json`; the B5 baseline went down from 1528.6 to 910.1 MB
and nothing was raised. Details, GCC/clang comparison and `## Tóm tắt`: `T790-memory-certification.md`.

Reservations:
- **The machine was not clean.** The task asks for no other compile running; the T558 gate ran in parallel (0–2 foreign
  axiomc2 processes at each run start). Memory spread was at most 0.2 MB, so I accept the memory results; the wall
  times are noisy.
- **One B6 wall pair exceeded 2 ×**: 2.11, 1.75, 1.82. The verdict uses medians, as the task says and as the script had
  fixed before measuring. The margin is thin.

Decisions:
- Added `certify.py` and its raw CSV under `tests/perf/memory`, so the certification can be repeated and audited.
  memgate reports the minimum RSS of its runs, which is unsuitable for a median and spread.
- `certify.py` checks each memory cap against the worst run, which is stricter than the median the task asks for.
- B6/B7 are not entries in `caps.json`: memgate has no such workloads, so the entries would check nothing. The note in
  the file says where they are measured.

## Files changed
- tests/perf/memory/baseline.json
- tests/perf/memory/caps.json
- tests/perf/memory/certify.py
- tests/perf/memory/m2_certification.csv
- _workspaces/reports/T790-memory-certification.md

## Tests
All in `build-snap-T790`; logs `_workspaces/T790_build3_default.log`, `T790_certify.log`, `T790_tests.log`.
- `python tools/build_axiomc.py --stage 3 --out build`: FIXED-POINT (O1) OK, STAGE0-GUARD OK (sha256 `09a8467bbda23e8b`).
- `python tests/perf/memory/certify.py --build-dir build --csv ../_workspaces/T790_certify.csv --runs 3`: CERTIFY PASS.
- `python tools/memgate.py --corpus full --runs 3 --build-log ... --update-baseline`: MEMGATE PASS (7 workloads), milestone M2.
- Negative checks: simulated B5 +13 % RSS fails under M2 (1028.4 > 1024) and passes under M1; a CSV with B6 altered to
  513 MB gives CERTIFY FAIL.
- `python -m unittest discover -s tools/tests/memgate`: 65 OK.
- `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal -j 1 tests/perf/memory tests/link/large_image tests/build/low_memory`:
  TOTAL 24 PASS 24 FAIL 0 SKIP 0 XFAIL 0 (1 cached).
- `python tools/archcheck.py`: 0 violations. `harness_check.py`: HARNESS OK.
- Not run: `taskgate` and the wider suite (left to the gate). No compiler or std source was changed.

## Spec deviations
none in the budgets. The "clean machine state" condition of the task was not met (see Reservations).

## Follow-ups
- B6 regression gate: no automatic check covers `--low-memory` self-build memory or wall time, so it could regress
  unnoticed after this certification. Proposal: a memgate buildlog workload `b6_selfbuild_low_memory` (cap 512 MB) for
  phase-gate sweeps, fed by a `build_axiomc.py --low-memory` log. Needs `tools/memgate.py`, `corpus.json` and `fullrun.py`.
- Re-measure the B6 wall ratio on an idle machine before T323: `certify.py --groups self`.
- B5 has about 11 % headroom, less than the 15 % RSS tolerance, so compiler growth will hit the cap before the ratchet.
- axiom0 → axiomc1 is at 4237.0 MB of its 4608 MB cap and grows with the compiler sources.

STATUS: COMPLETE round=0
