# T599u report

## Summary
- `print_int` accepts an argument whose integer type is not fixed yet
  (`TY_INT_VAR`: `let r = 1; print_int(r)`, `r + 1`, `-q`, a field, a loop
  counter); a later use fixes the type (`u8`/`i64`/`usize` in the test) or
  it defaults to `i32`. `print_int("x")` and `print_int(1.5)` are still
  `AX_TYPE_MISMATCH`, now with help text saying what to write.
- A `let` pattern that binds nothing (`let W { .. } = w`, nested
  struct/tuple/array nests of wildcards) no longer moves its source: the
  holder temporary is marked `MIR_LET_PATTERN_TEMP` and the holder rewrite
  neutralises its fill and drop, so `w` stays usable, can be moved later,
  and drops once with its owner — through a field, a closure capture and
  a view, and in `match w { W { .. } => .. }`.

## Verification (snapshot `build-snap-T599u`, Linux, `-j 2`)
- Targeted `obvious_flow` plus the two smoke cases that regressed in an
  earlier, wider version of the marker (`build/low_memory/low_memory_per_module`,
  `examples/grep`): 38 PASS / 0 FAIL / 0 SKIP `--no-cache`, WEAK-NATIVE 0,
  with the seed-A compiler built from the snapshot.
- Smoke: 54 PASS / 0 FAIL / 5 SKIP windows-only (not PASS), WEAK-NATIVE 1.
- `axiom0_parse_check --root build-snap-T599u`: OK.
- `archcheck.py`: clean (no output).
- New tests: `print_int_untyped.ax` (interp + native -O0/-O1, exact
  stdout), `empty_pattern.ax` (interp + native, exact stdout incl. drop
  order), `print_int_wrong_type.ax` (UI, help text).

- Fixed-point O1 OK: sha256 `3c077046093cb1a5…` (axiomc2 == axiomc3).

## Not verified
- Windows leg and `axiom0 build` on the bundle (CI decides).
- Full taskgate/memgate (QA stage).

## Files changed
- compiler/mir/builder.ax
- compiler/mir/drop.ax
- compiler/mir/lower/control.ax
- compiler/types/check/calls.ax
- tests/run/obvious_flow/empty_pattern.ax
- tests/run/obvious_flow/print_int_untyped.ax
- tests/ui/obvious_flow/print_int_wrong_type.ax
- _workspaces/reports/T599u-report.md

STATUS: COMPLETE round=0
