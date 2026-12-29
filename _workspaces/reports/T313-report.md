# T313 — Phase P13 gate (impl round 2)

## Summary

All round-1 child tasks are done and pushed (T651u/T651w/T651x, T442a/T442b,
T799x, T651v, T533b). P13 conformance is clean again and the Tier-2 full
sweep improved from 100 FAIL to 11 FAIL, but it is still not green on this
Linux host, and `harness_check.py` exits non-zero on three done task files.
Both blockers sit outside T313 paths. No bar was lowered.

## Evidence

- HEAD `68ca94f2`, snapshot `build-snap-T313` refreshed, compiler rebuilt
  `--stage 3 --opt O1`: `FIXED-POINT (O1) OK` sha256
  `285749c88a28a518…`, 7,995,904 bytes, peak ~857 MB/stage.
- P13 conformance (`--no-cache -j 2`, baseline applied):
  `TOTAL 204 PASS 142 FAIL 0 SKIP 62 XFAIL 0`, `BASELINE OK`,
  `WEAK-NATIVE 0`, windows-only skipped 62.
- Tier-2 full sweep (`axtest --no-cache -j 2 --exclude-requires
  axiom0-internal --baseline _workspaces/baseline-failures.txt`, ~37 min):
  `TOTAL 10815 PASS 9442 FAIL 11 SKIP 1362 XFAIL 0`, `WEAK-NATIVE 128`,
  windows-only skipped 1305. 9 ids in NEW FAILURES (11 entries; env_name
  fails on 3 legs).
- Memgate (`tools/memgate.py --corpus small --build-log <build log>`):
  `MEMGATE PASS (5 workload(s))`, all within caps on linux-x86_64.
- `reqcov.py --phase P13-low-level-systems-unsafe-frees`: only
  `REQ-SEC-123` (this gate) not done. `reqcov.py --strict`: gaps 0,
  `COVERAGE OK`. `tools/archcheck.py`: 511 files, 0 violations.
- `harness_check.py`: `HARNESS: 3 problems` — done task files T442b,
  T651w, T651x have no `## Acceptance` section (architect-written task
  files, outside T313 paths).

## Blocked — remaining full-suite failures (9 ids, all outside P13 paths)

1. Platform classification candidates (3): `build/std_reach/std_reach.test`,
   `run/panic_hook_slot/panic_hook_link.test`,
   `run/panic_hook_slot/qa_two_modules.test` — `@link("kernel32")` / DLL
   artifact kind unsupported on `x86_64-linux`; same class T651u/T651w
   classified windows-only, these were missed.
2. Real diagnosis needed (6): `run/tls_clobber/opcode_semantics.test`
   (build failure in generated opcode semantics), `std/handle_tables/*`
   x4 (stdout diff 155 vs 156 bytes, interp/native disagree, native-O0
   segfault in qa_handle_contention), `std/long_paths/env_name.ax`
   (stdout diff at byte 26 on interp+native+native-O1).

Plus harness: add `## Acceptance` headings to the three done task files
(or relax the checker for done tasks — architect decision).

## Follow-ups (proposed child tasks for the architect)

1. Classify std_reach + panic_hook_slot windows-only (extends T651w).
2. Diagnose handle_tables (segfault first), env_name, opcode_semantics.
3. Fix harness problems on T442b/T651w/T651x task files.
4. Then re-run T313 Tier-2 sweep.

## Files changed

- tests/conformance/p13/e13_6_fixed_addr/freestanding_fw_oracle.py
- tests/conformance/p13/README.md
- _workspaces/reports/phase-P13-review.md
- _workspaces/reports/T313-report.md

STATUS: BLOCKED Tier-2 full sweep on Linux 10815/9442/11 FAIL (9 ids: std_reach, panic_hook_slot x2, opcode_semantics, handle_tables x4, env_name) + harness 3 problems — all outside P13 paths; P13 conformance 142/142 PASS, memgate PASS
