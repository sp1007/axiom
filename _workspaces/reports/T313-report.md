# T313 — Phase P13 gate (impl round 3)

## Summary

Phase P13 gate is green on this Linux host. All round-2 blockers were cleared
by T651y (classification + harness headings) and T651z (handle_tables,
env_name, opcode_semantics), on top of the earlier child tasks
(T651u/T651w/T651x, T442a/T442b, T799x, T651v, T533b). Conformance, Tier-2
full sweep, memgate, reqcov, harness and archcheck all pass. No bar was
lowered at any round: 100 FAIL (round 1) → 11 FAIL (round 2) → 0 FAIL.

## Evidence

- HEAD `e4aa27a4`, snapshot `build-snap-T313` refreshed, compiler rebuilt
  `--stage 3 --opt O1`: `FIXED-POINT (O1) OK` sha256
  `2031c8da1d37fe8e…`, 7,998,448 bytes, peak ~858 MB/stage.
- P13 conformance (`--no-cache -j 2`, baseline applied), exit 0:
  `TOTAL 204 PASS 142 FAIL 0 SKIP 62 XFAIL 0`, `BASELINE OK`,
  `WEAK-NATIVE 0`, windows-only skipped 62.
- Tier-2 full sweep (`axtest --no-cache -j 2 --exclude-requires
  axiom0-internal --baseline _workspaces/baseline-failures.txt`, ~101 min
  under tight RAM), exit 0:
  `TOTAL 10815 PASS 9450 FAIL 0 SKIP 1365 XFAIL 0`, `BASELINE OK`,
  `WEAK-NATIVE 128`, windows-only skipped 1308.
- Memgate (`tools/memgate.py --corpus small --build-log <build log>`),
  exit 0: `MEMGATE PASS (5 workload(s))`, all within caps on linux-x86_64
  (b1 6.7/6.8 MB, b2 23.3, b3 51.1, b4 47.1 rss).
- `reqcov.py --phase P13-low-level-systems-unsafe-frees`: only
  `REQ-SEC-123` (this gate) not done. `reqcov.py --strict`: gaps 0,
  `COVERAGE OK`, exit 0.
- `harness_check.py`: `HARNESS OK`, exit 0 (one pre-existing WARN about the
  optional guard hook). `tools/archcheck.py`: 511 files, 0 violations.

## Notes

- The 62 conformance SKIP and 1308 sweep windows-only skips are native
  Windows legs classified with lifting tasks, not xfails hiding spec gaps;
  interp legs keep running on Linux. The Windows CI hosted subset remains
  the final proof for those legs.
- Epic exit criteria are demonstrated by the conformance index in
  `tests/conformance/p13/README.md` plus the review in
  `_workspaces/reports/phase-P13-review.md`.

## Follow-ups

- Architect phase review items (spec drift, shortcuts to retire) as listed
  in `phase-P13-review.md`.

## Files changed

- tests/conformance/p13/e13_6_fixed_addr/freestanding_fw_oracle.py
- tests/conformance/p13/README.md
- _workspaces/reports/phase-P13-review.md
- _workspaces/reports/T313-report.md

STATUS: COMPLETE round=3
