# T559b QA — tuple `Clone`, `PartialOrd`, `Default` (arity 2–4)

Snapshot `build-snap-T559b`, branch `muse`, Linux, `python3`, `-j 2`.
Report under review: `STATUS: COMPLETE round=0`.

## Gate
- `tools/taskgate.py --task T559b -j 2`: exit 0. axtest TOTAL 3000,
  PASS 2217, FAIL 0, SKIP 783 (windows-only/other-platform, not PASS),
  XFAIL 0; BASELINE OK, failing ids none; WEAK-NATIVE 0 in the run and
  0 in the task's own/changed tests.
- memgate (inside taskgate, corpus small, milestone M2): PASS, 5/5
  workloads within caps.
- archcheck (inside taskgate and standalone): 521 files, 0 violations.
- Targeted `axtest.py --no-cache -j 2 std/core_impls`: TOTAL 19,
  PASS 19, FAIL 0, WEAK-NATIVE 0.
- Smoke `axtest.py --smoke -j 2`: TOTAL 60, PASS 55, FAIL 0, SKIP 5
  windows-only, WEAK-NATIVE 0.
- `axiom0_parse_check.py --root build-snap-T559b`: OK.
- `taskctl.py changes T559b`: exit 0, exactly the 4 files in the
  report plus the report itself.
- `harness_check.py`: 3 pre-existing problems not in this change set
  (T559y/T559z have no Acceptance section; `core.hooksPath=/dev/null`
  in this VM).

## Adversarial probing (probe test in snapshot, removed after)
- NaN in the first element of an arity-4 tuple vs a differing later
  element: `None` (first non-Equal result wins, later elements never
  rescue it).
- Greater in the first element with NaN second: `Greater`.
- Less decided at the third element: `Less`.
- `-0.0` vs `0.0` Equal, then NaN vs `1.0`: `None`.
- `Clone` of `(D, i32, D)` with droppable `D`: both elements cloned
  (`clone 1 clone 2`), copy drops `10`, `20` and original drops `1`,
  `2`, each exactly once, forward element order (SPEC-12 field order).
  Probe PASS 3/3 (interp, native, native-O1), WEAK-NATIVE 0.

## Mutation
- Expected stdout `partial NLGEGNLGN` → `partial NLGEGNLGX` in the
  snapshot copy of the new test: FAIL 3/3 modes. Restored
  byte-identical (sha256 `f8e88944…` before and after), PASS 3/3.

## Not verified
- Windows native/hosted subset (CI decides).
- Fixed-point taken from the impl report (`22f7a205…`); not rebuilt
  in QA.

VERDICT: PASS round=0
