# T799y QA — round 1

Gate in snapshot `build-snap-T799y` (branch `muse`, Linux, `-j 2`):

- `taskctl changes T799y` exit 0: only `compiler/typeck_traits/session.ax`
  plus the report, inside the extended paths. No test file changed; the
  `std_index_release` comparison is still exact (`peak_huge_long !=
  peak_huge_short`), not widened.
- taskgate exit 0: TOTAL 120 PASS 113 FAIL 0 SKIP 7, BASELINE OK,
  WEAK-NATIVE 0, archcheck 519 files clean, smoke-check OK, memgate PASS
  5 workloads (small corpus, M2).
- Smoke separate: TOTAL 61 PASS 56 FAIL 0 SKIP 5 windows-only (not PASS).
- `axiom0_parse_check` OK. Harness: only the 3 pre-existing problems
  (T559y/T559z missing Acceptance, hooksPath environment).

Acceptance, independently rerun:

- 50 runs of `axiomc2 build -O1 --mem-report --std-root std -o out
  examples/json_fmt/main.ax`: one single set of arena numbers at every
  stage (`sess=286225`, total arenas 11633106); only the `ws_peak` RSS
  fraction varies, which is not an arena number.
- `std_index_release` 20/20 runs PASS (`--no-cache`, TOTAL 1 PASS 1 each).

Adversarial mono order: a program instantiating two generic functions at
11 types each (22 instances, same call sites shape) built 30 times:
identical arena numbers at every stage, byte-identical output binary
30/30, and the program exits 42 as written. Tie analysis of the sort key:
candidates equal on (span, symbol, kind, argument TypeIds) are the same
instance, so residual order cannot change names or ids.

Mutation: inverting the exact comparison in the snapshot copy of
`check_std_index_release.py` (`!=` to `==`) makes the test FAIL
(TOTAL 1 FAIL 1); restored byte-identical (sha256
`0fd627b7…` before and after).

Not verified: Windows native run and the original sweep-19 flake on
Windows — CI decides. No MIR/HIR shape change, so
`tests/conformance/p15` not required.

VERDICT: PASS round=1
