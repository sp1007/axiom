# T799z QA — round 0

Snapshot `build-snap-T799z`, Linux, `-j 2`. Change set verified with
`taskctl changes T799z` (exit 0): `tools/bootstrap.py`,
`tests/perf/memory/stage1_stubs.txt`, report. Memory baseline/caps
unchanged (`git diff HEAD` on `baseline.json`/`caps.json` empty) — the
limit was not raised. Harness: 3 pre-existing problems (T559y/T559z no
Acceptance, hooksPath), none from this change.

## Gate

- taskgate (`--changed` the 2 files): axtest TOTAL 77 PASS 76 FAIL 1;
  the one failure, `perf/memory/std_index_release`, is a peak-arena
  root-path-length mismatch (short 11633183 vs long 11633196) in a
  compiler this change does not touch; rerun alone `--no-cache` it
  PASSes (with stage1_bundle: TOTAL 6 PASS 4 FAIL 0 SKIP 2). Tool
  self-tests PASS (memsched 1 known failure, also at HEAD); archcheck
  clean; WEAK-NATIVE 0 in the task's own tests.
- memgate small: PASS 5/5 workloads.
- smoke: TOTAL 60 PASS 55 FAIL 0 SKIP 5 (windows-only, not PASS).
- archcheck: 519 files, 0 violations. `axiom0_parse_check`: OK.
- stage1_bundle: `stub_mechanism` + `qa_scanner_edges` PASS;
  `reduced_compiler`/`full_stage1_parity` SKIP windows-only (not PASS).
  Ran `check_reduced_compiler.py` directly in the snapshot:
  **T794 reduced compiler OK (4119 functions stubbed, self-build
  byte-identical)**.
- Mutation: appended an ineligible `compiler.diag qa_mutation_fn` line
  to the snapshot stub list → `stub_mechanism` FAIL as expected;
  restored byte-identical (sha256 `64f0c84d…` before/after) → PASS.

## Not verified

- `memgate` `b5_axiom0_stage1` and the full axiom0 chain
  (FIXED-POINT / STAGE0-GUARD, no complete-bundle retry): axiom0 is
  Windows-only; CI/sweep decides. The Linux proxy numbers are in the
  impl report and are not a measurement of that workload.
- Recording on Windows after the portable-coverage change.

VERDICT: PASS round=0
