# T313 — Phase P13 gate (impl round 1)

## Summary

Round-0 blockers T651u (diag/PE classification), T799x (own_scaling) and
T651v (low_memory CI) are done and pushed. P13 conformance is again clean.
The Tier-2 full `--no-cache` sweep was actually run this round (round 0
stopped it early); it is not green on this Linux host: 100 failures, all
outside P13 conformance and outside this task's paths. No bar was lowered.

## Evidence

- HEAD `8eae0a01`, snapshot `build-snap-T313` refreshed, compiler rebuilt
  `--stage 3 --opt O1`: `FIXED-POINT (O1) OK` sha256
  `e57dca88cba81a50…`, 7,995,904 bytes, peak ~857 MB.
- P13 conformance (`--no-cache -j 2`, baseline applied):
  `TOTAL 204 PASS 142 FAIL 0 SKIP 62 XFAIL 0`, `BASELINE OK`,
  `WEAK-NATIVE 0`, windows-only skipped 62.
- Tier-2 full sweep (`axtest --no-cache -j 2 --exclude-requires
  axiom0-internal --baseline _workspaces/baseline-failures.txt`, ~50 min):
  `TOTAL 10815 PASS 9419 FAIL 100 SKIP 1296 XFAIL 0`, `WEAK-NATIVE 128`,
  windows-only skipped 1239. `BASELINE NOW PASSING:
  perf/build_scaling/build_scaling_o1.test` (ratchet candidate).
- `reqcov.py --phase P13-low-level-systems-unsafe-frees`: only
  `REQ-SEC-123` (this gate) not done. `reqcov.py --strict`: gaps 0,
  `COVERAGE OK`. `harness_check.py`: `HARNESS OK` (one optional-hook WARN).
  `tools/archcheck.py`: 511 files, 0 violations.

## Blocked — full-suite failure classes (100 FAIL, 69 ids in NEW FAILURES)

1. Selfhost bundle native legs (~57 entries): `@link("kernel32")`
   unsupported on `x86_64-linux` (abi/ast/cap/kernel/lex/obj/opt/own/parse/
   parser/resolve/source/traits/typeck/verify bundles, native + native-O1).
   Same class T651u classified for diag/PE, but the remaining bundles were
   never classified windows-only; interp legs pass.
2. `std/num/*` (21 tests): `AX_IO_WRITE_FAILED: cannot write
   /tmp/.../<name>_O0` — output-path handling on Linux, needs diagnosis
   (real bug or fixture assumption), not classification by fiat.
3. Windows-named std tests not in windows-only list:
   `std/fs_links/*_windows`, `std/host_services/host_services_windows`,
   `std/long_paths/*_windows`, plus `std/long_paths/env_name.ax` stdout
   diff and `std/handle_tables/*` diffs.
4. Bootstrap/obj-link: `build/stage1_bundle/reduced_compiler.test`,
   `selfhost/fixedpoint/fixedpoint.test`,
   `selfhost/stage1/stage1_bootstrap.test`,
   `selfhost/obj_link_driver/{axiomc_e2e,qa_axiomc_cli_edges}.test`,
   `qa_obj_link_driver_smoke.ax` interp exit 101,
   `qa_t442_obj_link_driver_bounds.test` (baseline id, still failing).
5. `build/std_reach/std_reach.test`, `run/panic_hook_slot/*` (dll/@link on
   Linux), `run/tls_clobber/opcode_semantics.test` build failure.

All fixes/classifications live outside T313 paths
(`tests/conformance/p13`, `_workspaces/reports/phase-P13-review.md`):
windows-only list, baseline, std fixtures, or compiler. Windows CI hosted
subset is separately down to the single low_memory id fixed by T651v,
awaiting CI confirmation on the new head.

## Follow-ups (proposed child tasks for the architect)

1. Classify remaining selfhost bundle native legs windows-only (mode-scoped,
   lifting task T659) + windows-named std tests — extends T651u pattern.
2. Diagnose `std/num` AX_IO_WRITE_FAILED on Linux (compiler/driver or fixture).
3. Bootstrap/obj-link Linux ids: reduced_compiler, fixedpoint, stage1_bootstrap,
   obj_link_driver e2e/cli_edges/smoke.
4. Remove `perf/build_scaling/build_scaling_o1.test` baseline line (now passing).
5. Then re-run T313 Tier-2 sweep + memgate.

## Files changed

- tests/conformance/p13/e13_6_fixed_addr/freestanding_fw_oracle.py
- tests/conformance/p13/README.md
- _workspaces/reports/phase-P13-review.md
- _workspaces/reports/T313-report.md

STATUS: BLOCKED Tier-2 full sweep on Linux 10815/9419/100 FAIL (unclassified selfhost @link native legs, std/num IO-write, windows-named std, bootstrap/obj-link ids) — all outside P13 paths; P13 conformance 142/142 PASS
