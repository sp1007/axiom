# T563b QA — round 1

## Gate (snapshot `build-snap-T563b`, Linux, `-j 2`)
- taskgate `--task T563b`: exit 0, TOTAL 165 PASS 159 FAIL 0 SKIP 6
  (windows-only), BASELINE OK, failing ids none, WEAK-NATIVE 0,
  archcheck 519 files clean, memgate PASS (5 workloads).
- Targeted `qa_gen_generic_nested gen_generic` (`--no-cache`):
  TOTAL 8 PASS 8 FAIL 0, WEAK-NATIVE 0. The round-0 finding (generic
  `gen fn` instance consumed inside a non-generic `gen fn` body dying
  with `AX_VERIFY_CALL_SIGNATURE`) is fixed: `qa_gen_generic_nested.ax`
  passes interp/native/native-O1 with stdout `122\n35\n`.
- Fixed point: `axiomc2 == axiomc3` (and `_O1` copies) sha256
  `fe7d292a…`, matching the report.
- `axiom0_parse_check.py --root build-snap-T563b`: OK.
- `taskctl changes T563b`: exit 0, exactly the report's file list.
- harness_check: 2 problems, neither from this task — the
  pre-existing environment `core.hooksPath=/dev/null` and T559z's
  missing Acceptance section (parallel ci_fix task).

## Adversarial probing (snapshot compiler)
- Two-level nesting, non-generic outer → generic `mid<R>` → generic
  `g<R>` with Drop locals at each level: sum 422, drop sequence `357`
  (each value exactly once, innermost first).
- Generic `gen fn` instance consumed inside a non-generic `async fn`
  (via `block_on`): result 9.
- Generic `async fn` instance consumed inside a non-generic `gen fn`
  body: sum 13.
- Round-0 probing still covered by the gate: panic during resume,
  drop after 0/1/all yields, uninstantiated-template ownership
  rejection (ui tests in the targeted set).

## Mutation
Expected stdout of `qa_gen_generic_nested.ax` mutated `122` → `123`
in the snapshot: targeted run FAIL 3/3; restored byte-identical
(sha256 `fbd89c9d…` before and after), PASS 3/3 again.

## Not verified
Windows leg, STAGE0-GUARD.

## Files changed
- tests/run/generators/qa_gen_generic_nested.ax
- _workspaces/reports/T563b-qa.md

VERDICT: PASS round=1
