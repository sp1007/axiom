# T558p QA — round 0

Gate in snapshot `build-snap-T558p` (Linux, `-j 2`), report
`STATUS: COMPLETE round=0`:

- `taskgate.py --task T558p --changed @changed.txt -j 2` (changed = the 14
  files of the report): exit 0, axtest `TOTAL 731 PASS 638 FAIL 0 SKIP 93`,
  BASELINE OK, WEAK-NATIVE 0 in the task's own tests, archcheck clean,
  smoke-check OK, memgate PASS (5 workloads, milestone M2).
- Targeted `axtest.py -j 2 --no-cache run/closure_forms ui/closure_forms`:
  TOTAL 21 PASS 21 FAIL 0 SKIP 0, WEAK-NATIVE 0 (includes the 500-program
  generator: `check` never `AX_VERIFY_*`, interp == native).
- Smoke `axtest.py -j 2 --smoke`: TOTAL 59 PASS 54 FAIL 0 SKIP 5
  (windows-only).
- `tools/archcheck.py`: 534 files, 0 violations.
- `axiom0_parse_check.py --root build-snap-T558p`: OK.
- `harness_check.py`: 3 pre-existing problems (T559y/T559z Acceptance,
  hooksPath), none from this task.
- `taskctl changes T558p`: exit 0.

Adversarial (own programs, snapshot `axiomc2`):

- Diverging closure with no annotation stored in `Holder<F>`, passed to
  `twice<F: FnMut<i32>>` mutating a captured `n`, plus a nested diverging
  closure: `check` exit 0, `run` prints `23 42 12` as hand-computed.
- The same mutating capture passed as `Fn<i32>` is refused with
  `AX_TRAIT_UNSATISFIED_BOUND` (not an `AX_VERIFY_*` code).
- `|| -> i32 { return true; }` is refused with `AX_TYPE_MISMATCH` at the
  returned value.

Mutation: expected stdout `fnp 42 43 44 45` -> `... 46` in
`tests/run/closure_forms/fn_param.ax` gives FAIL 3/3 modes; restored
byte-identical (sha256 unchanged) and green again 3/3.

Not verified: Windows leg / `axiom0 build` on the bundle (CI decides);
FIXED-POINT taken from the impl report. The shared tree also holds T599v
WIP outside this task's paths; it is not part of this verdict.

VERDICT: PASS round=0
