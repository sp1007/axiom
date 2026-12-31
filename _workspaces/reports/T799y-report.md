# T799y report — round 1

## Cause (round 0, unchanged)
`mono_collect_thir_substs` (`compiler/typeck_traits/session.ax`) created mono
instances in slot order of the address-keyed `thir.expr_substs` hash map.
Slot order follows heap addresses (ASLR), and creation order assigns the
mangled-name counter (`I<counter>E`) and symbol ids, so interned names and
`sess` arena bytes differed between equal runs (proof round 0: 20 runs under
`setarch -R` identical).

## Fix
Candidates are collected first (span file/start/end, target symbol, expr
kind, target item, subst slice), heapsorted by (span, symbol, kind, argument
TypeIds) in a heap buffer freed after use (not in any session arena, so
SPEC-76 byte totals are untouched), and instances are created in that
deterministic order. The test comparison was not widened; no test changed.

## Verification (snapshot build-snap-T799y, Linux, -j2)
- `axiom0_parse_check` OK (after parenthesizing field comparisons).
- Stage-3 build FIXED-POINT (O1) OK, sha256 `766444dc…`, 8489808 bytes.
- Acceptance 1: 50 runs of `axiomc2 build -O1 --mem-report --std-root std
  -o out examples/json_fmt/main.ax` give one single set of arena numbers
  (`sess=286225` at own/mono/total in all 50; only `ws_peak` RSS varies,
  which is not an arena number).
- Acceptance 2: `std_index_release` 20/20 runs PASS (TOTAL 2 PASS 2 each).
- Targeted `mono traits generic`: TOTAL 739 PASS 713 FAIL 0 SKIP 26
  (windows-only, not PASS), WEAK-NATIVE 6 pre-existing in that filter.
- Smoke: TOTAL 57 PASS 52 FAIL 0 SKIP 5 windows-only.
- archcheck: 519 files, 0 violations.
- No MIR/HIR shape change, so `tests/conformance/p15` not required.
- Not verified: Windows native run (CI decides); full taskgate (QA).

## Files changed

- `compiler/typeck_traits/session.ax`
- `_workspaces/reports/T799y-report.md`

STATUS: COMPLETE round=1
