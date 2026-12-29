# T588z QA

## Round 0
Gate in snapshot build-snap-T588z (Linux, python3 -j2), independent of impl:
- Fix present: `(place.proj_count) < 2` at compiler/own/init.ax:1353.
- Checker direct: both Windows and Linux bundles clean, rc=0.
- Mutation: reverting to `place.proj_count < 2` in snapshot makes checker
  FAIL on both bundles (rc=1, exact original line); restored byte-identical
  (sha256 1b032f73…), checker clean again.
- Targeted `axiom0_field_lt_check enum_drop`: TOTAL 18 PASS 18 FAIL 0,
  WEAK-NATIVE 0.
- Smoke: TOTAL 57 PASS 52 FAIL 0 SKIP 5.
- archcheck: 511 files, 0 violations. Harness OK.
- `taskctl changes T588z` exit 0, exactly the 3 reported files + report.
- axiom0 leg: identical one-line patch already proven in triage to build the
  reduced Windows bundle rc=0; definitive leg is Windows CI after push.
VERDICT: PASS round=0
