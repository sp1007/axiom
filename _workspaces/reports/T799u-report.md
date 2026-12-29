# T799u report — Update two stale perf tests (`yield_now` works on Linux, `mark_copy` sub-timer)

## What changed

`tests/perf/typeck_scaling/qa_linux_first_error.py`: the refused operation is now an `aio_*` intrinsic, the
class `compiler/driver/target_linux.ax` still refuses for `x86_64-linux` (`std.thread.yield_now` works there
since T651j, and foreign `extern "C"` declarations are allowed since T066, so neither old case could fail
any more).

- Case `tables`: static table `T` of `aio_create` values, then static table `U` of `aio_destroy` values.
  The one error names `` `aio_create` `` at the first table (`:4:1`); `aio_destroy` must not appear, so the
  absent-text check names an operation that would really be refused and proves the pass stops at the first.
- Case `repeat`: `aio_create` is named once, in `make_reactor`, and repeat arrays of `make_reactor` in two
  functions (`a`, `b`) both reach it. Exactly one `AX_TARGET_UNSUPPORTED_OP` is reported, at that first
  reference (`:4:5`); the second function's reference line (`.ax:13:`) must not appear. (Referencing
  `aio_create` directly in both repeat arrays reports both user edges, so the operation is reached through
  the one named function, as `yield_now` was reached through std.)

`tests/perf/own_scaling/own_wave2_subtimers_and_scaling.py`: `mark_copy` (T595) added to
`EXPECTED_OWN_SUB` between `mir_drop` and `own_rest`, matching the emission order in
`compiler/driver/pipeline.ax`. The list stays exact and ordered; no subset check, no scaling-limit change.
The docstring count went from 9 to 10 sub-timers.

## Verification (Linux, `build/axiomc2`, snapshot `build-snap-T799u`)

- Direct: `qa_linux_first_error.py` — `OK first error: tables`, `OK first error: repeat`, exit 0.
- Snapshot targeted: `axtest -j 2 perf/typeck_scaling/qa_linux_first_error
  perf/own_scaling/own_wave2_subtimers_and_scaling` — TOTAL 2 PASS 2 FAIL 0 SKIP 0.
- Smoke in snapshot: TOTAL 61 PASS 56 FAIL 0 SKIP 5. Archcheck: 511 files, 0 violations.

## Mutation proof

- `repeat` expecting the second place (`:13:13`, absent `.ax:4:`) instead of the first: `FAIL first
  error: repeat`, exit 1 — the single error is at `:4:5`.
- Dropping `mark_copy` from `EXPECTED_OWN_SUB` against a full 10-line `time-own:` block:
  `parse_own_timers` raises `time-own: sub-timers mismatch: got [..., 'mir_drop', 'mark_copy',
  'own_rest'], expected [..., 'mir_drop', 'own_rest']`. The exact ordered list still has teeth.

## For the architect / QA

Both tests now pass, so both baseline lines should be removed from
`_workspaces/baseline-failures.txt` (lines 32–33 at HEAD fa88e28c):

- `perf/typeck_scaling/qa_linux_first_error.test   fixture-regen:yield-now-on-linux   T799u`
- `perf/own_scaling/own_wave2_subtimers_and_scaling.test   fixture-regen:mark-copy-subtimer   T799u`

Not edited here: the file is outside this task's `paths:` (it is in `locks:` only).

## Files changed
- tests/perf/typeck_scaling/qa_linux_first_error.py
- tests/perf/own_scaling/own_wave2_subtimers_and_scaling.py
- _workspaces/reports/T799u-report.md

STATUS: COMPLETE round=0
