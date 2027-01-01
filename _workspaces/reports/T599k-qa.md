# T599k QA

## Round 0

Gate in snapshot `build-snap-T599k` (Linux, `-j 2`), report `STATUS: COMPLETE round=0`.

- taskgate: exit 0; TOTAL 546 PASS 457 FAIL 0 SKIP 89 XFAIL 0 (325 ids: own 22,
  affected 276, smoke 33); BASELINE OK; WEAK-NATIVE 0 in own/changed tests;
  archcheck 526 files, 0 violations; memgate PASS 5 workloads (small corpus).
- Targeted `ui/compiler_ends run/checker_limits --no-cache`: TOTAL 48 PASS 48
  FAIL 0 SKIP 0, WEAK-NATIVE 0 — includes `assoc_growing_err`, the two new ui
  tests, `assoc_{zip,wrap,indirect,once}_ok`, `assoc_type_recursion_ok`,
  `assoc_mutual_ok`.
- Smoke: TOTAL 60 PASS 55 FAIL 0 SKIP 5 (windows-only skips, not PASS).
- `axiom0_parse_check --root build-snap-T599k`: AXIOM0-PARSE OK.
- harness_check: 6 problems, none from T599k (T564z front-matter, T559y/T559z
  missing Acceptance, hooksPath=/dev/null — all pre-existing/other tasks).
- `taskctl changes T599k`: REFUSED only because `inst_depth.ax` lies inside the
  paths of running ci_fix T564z; the 4 task files + report are as listed.

Adversarial probes (own, `check`, timeout 5 s):
- Three-function identity chain into growing `count`: `AX_TYPE_INSTANTIATION_DEPTH`
  in 0.06 s.
- Mutual where both functions step through `Tail`: same error in 0.01 s.
- Indirect shrinking through `outer` (4 levels): checks clean, rc 0.

Mutation: `assoc_mutual_ok` stdout expectation 3→4 in snapshot → FAIL 3/3;
restored byte-identical → PASS 3/3.

Acceptance: indirect and mutual programs end <2 s with the depth error (ui
tests); the four `assoc_*_ok`, `assoc_type_recursion_ok`, `assoc_growing_err`
pass; report names the cause with measurements. Known remaining hole recorded
in the report (`mb_mono_find_or_create` has no depth check; outside paths) —
not part of this task's acceptance. Not verified: Windows leg (CI decides).

## Files changed

- _workspaces/reports/T599k-qa.md

VERDICT: PASS round=0
