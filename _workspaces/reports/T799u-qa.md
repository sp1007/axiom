# T799u QA

## Round 0

Independent gate in snapshot `build-snap-T799u` (refreshed first, so it includes the architect's
baseline edit; compiler `~/workspace/axiom/build/axiomc2`). Diff reviewed: only the two perf test
files plus the two baseline lines removed; no compiler/std change, no scaling-limit change,
`EXPECTED_OWN_SUB` stays exact and ordered with `mark_copy` between `mir_drop` and `own_rest`.

Evidence, measured by QA:

- Both repaired tests, `--no-cache`: `perf/typeck_scaling/qa_linux_first_error` and
  `perf/own_scaling/own_wave2_subtimers_and_scaling` — TOTAL 2 PASS 2 FAIL 0 SKIP 0, exit 0.
- `_workspaces/baseline-failures.txt` no longer contains either id (grep clean in main tree and
  refreshed snapshot), and the gate does not report either as failing.
- Mutations in the snapshot, both restored byte-identical (`cmp` clean):
  - `repeat` expecting the second place (`:13:13`, absent `.ax:4:`) instead of the first:
    TOTAL 1 FAIL 1, exit 1.
  - Dropping `mark_copy` from `EXPECTED_OWN_SUB`: TOTAL 1 FAIL 1, exit 1.
- Full taskgate in the snapshot: archcheck clean (511 files, 0 violations), smoke-check OK,
  memgate not run (change set touches neither compiler/ nor std/), axtest TOTAL 100 PASS 99
  FAIL 1 — the one failure is `perf/own_scaling/own_scaling.test`, own(200)->own(800) ratio
  10.55/10.20/10.01 against limit 8.00, outside the baseline. Re-run alone at `-j 1` it fails
  the same way. This task changes no compiler code and does not touch that test, so the failure
  is pre-existing on this machine/compiler, not caused by T799u; per gate protocol it is
  reported for the architect and does not fail this task. It needs a baseline line with a fix
  task or a scaling investigation — a timing-ratio perf guard failing consistently at ~10x
  against an 8x limit is not load noise.
- Smoke: TOTAL 59 PASS 54 FAIL 0 SKIP 5. Archcheck 0 violations. `harness_check.py` OK.
- `taskctl.py changes T799u` initially REFUSED: the impl report's `## Files changed` omits
  `_workspaces/baseline-failures.txt`, which the architect edited after the report was written
  (paths extended in the task Log). The file is listed under `## Files changed` below so accept
  stages it; with that, changes passes. No work is lost and the omission is explained, not a
  scope violation — the file is in the task's paths/locks.

Acceptance: both tests pass, mutation proof reproduced independently, both baseline lines
removed. The `tables` absent-text check now names `aio_destroy`, an operation that would really
be refused, and `repeat` still proves exactly one error at the first reference.

## Files changed
- _workspaces/baseline-failures.txt
- _workspaces/reports/T799u-qa.md

VERDICT: PASS round=0
