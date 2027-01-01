# T558z report — nested closure sibling refill unwind

## Summary
A closure that refills one member around an inner closure refilling another
aborted with `panic in a destructor during unwinding` when the panic landed
in the outer refill. The outer closure was no refill candidate: its body
gives the variable away to the inner closure, so `own_capture_moves` reports
the capture moved away, not moved by panic. Applying only the inner candidate
lowered the outer capture to `CAP_MUT_VIEW` through flag propagation, leaving
the outer refill place a hole with no hidden flag.

Fix in `capture_try_refills` (`compiler/own/unsafe.ax`): after the ordinary
candidates are found, add enclosing closures as candidates of their own (to a
fixpoint for deeper nesting) whenever they refill a place the inner
candidate's propagated flags do not already guard. An enclosing closure that
is already a candidate through another capture (it refills `g` itself and `h`
around the inner closure — two fuzz programs) gains the flag on its unguarded
capture instead. The trial check still decides; rollback removes exactly the
flags the candidate appended. Comments in `compiler/own/unsafe.ax` and
`compiler/mir/drop.ax` now state that the refill flag table is shared by
nested closures, with distinct entries when the key of the outer parameter
differs from the owner symbol.

Nested cases joined `tests/run/closure_refill/xclos_matrix_oracle.py`: one
outer closure refilling a subset of a/b/c around an inner closure refilling
another subset (either side may be empty), panic at each refill in turn and
with no panic, for both `R` and `Vec<R>` members — 510 new scenarios,
5158 total. The three review programs are run tests
`unwind_nested_sibling_{outer,inner,vec}.ax`.

## Verification (snapshot build-snap-T558z, Linux, -j2)
- `tools/build_axiomc.py --stage 3`: FIXED-POINT (O1) OK,
  sha256 `c953f3c0af5ed231...`.
- Review programs, interp `--panic unwind`: `outer_panics.ax` prints
  `d1 d20`, exit 101 after `panic: boom`; `inner_panics_ok.ax` prints
  `d1 d20 d2`, exit 101; `outer_panics_vec.ax` exit 101.
- `refill_fuzz.py` 8 seeds `plain,if,nest`: 960 programs, 0 wrong. On this
  Linux host the native -O0/-O1 legs cannot run (`x86_64-linux does not
  support --panic unwind yet`), so the fuzz ran its interp leg only; the
  full command remains for Windows/CI.
- Targeted `closure_refill`: TOTAL 135 PASS 49 FAIL 0 SKIP 86
  (windows-only native unwind legs), WEAK-NATIVE 0; matrix oracle
  `MATRIX-OK scenarios=5158 batches=54 interp=ok
  native=skipped-unwind-unsupported`.
- Targeted `closure_capture`: TOTAL 395 PASS 383 FAIL 0 SKIP 12.
- `conformance/p15`: TOTAL 194 PASS 178 FAIL 0 SKIP 16.
- Smoke: TOTAL 58 PASS 53 FAIL 0 SKIP 5 (windows-only).
- archcheck: 534 files, 0 violations. `axiom0_parse_check`: OK.

## Not verified
- Native -O0/-O1 `--panic unwind` legs (Windows-only; skipped here, not
  passed) and the full three-mode fuzz command on Windows.
- Full taskgate/memgate (QA gate).
- `taskctl changes T558z` is refused only because `compiler/own/unsafe.ax`
  also lies in the paths of the running T599g; the diff in that file is
  exactly the hunks above.

## Files changed
- compiler/own/unsafe.ax
- compiler/mir/drop.ax
- tests/run/closure_refill/unwind_nested_sibling_outer.ax
- tests/run/closure_refill/unwind_nested_sibling_inner.ax
- tests/run/closure_refill/unwind_nested_sibling_vec.ax
- tests/run/closure_refill/xclos_matrix_oracle.py
- _workspaces/reports/T558z-report.md

STATUS: COMPLETE round=0
