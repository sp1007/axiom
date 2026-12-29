# T588z report — axiom0 cannot parse field access before `<`

## Summary
Frozen axiom0 parses `place.proj_count < 2` (compiler/own/init.ax, from T588b)
as generic arguments and fails the Windows bootstrap with
AX_PARSE_EXPECTED_TYPE (CI #348). Parenthesised the field:
`(place.proj_count) < 2`, with a comment recording why. No semantics change:
stage-3 fixed-point sha256 is unchanged from T589 (`4ffae08b…76263`).

## Pin
New `tests/selfhost/axiom0_field_lt_check.py` (+ `.test`) scans both target
bundles — the exact axiom0 input — with comments and string/char literals
blanked, and flags `.ident <` unless `<=`, `<<`, or a generic method call
`.ident<...>(`. Self-checks assert it catches the original bug and spares the
legal forms. Lesson: no `field < expr` in compiler/std code that enters the
bundle; use parentheses or `<=`.

## Verification (snapshot build-snap-T588z, Linux, -j2)
- `build_axiomc.py --stage 3`: FIXED-POINT (O1) OK, sha256 `4ffae08b…76263`,
  peak ~862 MB.
- Targeted `axiom0_field_lt_check enum_drop`: TOTAL 18 PASS 18 FAIL 0,
  WEAK-NATIVE 0.
- Smoke: TOTAL 59 PASS 54 FAIL 0 SKIP 5.
- archcheck: 511 files, 0 violations. Harness OK.
- axiom0 leg: triage already proved the identical one-line patch builds the
  reduced Windows bundle rc=0 (axiomc1.exe PE32+, 0 errors); the axiom0
  scratch build was lost in a service restart before re-running here, so the
  definitive leg is Windows CI after push. The checker confirms both bundles
  now contain no `field < expr` outside comments/strings.

## Files changed
- compiler/own/init.ax
- tests/selfhost/axiom0_field_lt_check.py
- tests/selfhost/axiom0_field_lt_check.test
STATUS: COMPLETE round=0
