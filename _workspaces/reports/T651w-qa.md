# T651w — QA round 0

Gate run independently in snapshot `build-snap-T651w` (compiler
`build-snap-T313/build/axiomc3_O1`, Linux, python3, -j 2, --no-cache).

## Evidence
- Diff scope: only `tests/windows-only.list` (+61 lines: 28 selfhost bundles ×
  [native]/[native-O1] mode-scoped with reason + lifting task T659, 5 windows
  std tests whole-test with proposed Linux-variant follow-up) and
  `_workspaces/baseline-failures.txt` (one line removed). No baseline
  additions, no cap weakening.
- Named ids (the 33 unique ids from the added lines): exit 0,
  TOTAL 84 PASS 23 FAIL 0 SKIP 61, WEAK-NATIVE 0, WINDOWS-ONLY skipped 61.
  The 23 passes are the interp legs, still running. The other 5 bundles
  (qa_kernel_interner, qa_obj_link_driver_diff, qa_opt_unit, qa_parse_native,
  qa_parser_diff_corpus_wide) have no interp leg, so only their two native
  legs skip; the reason text's "interp leg still runs" is inert for them.
- Baseline: `build_scaling_o1` line is gone (grep count 0) and the test
  itself passes: TOTAL 1 PASS 1 FAIL 0, exit 0.
- Smoke: TOTAL 61 PASS 56 FAIL 0 SKIP 5, exit 0.
- archcheck: 511 files scanned, 0 violations.
- harness_check: 4 problems, all pre-existing task-format notes
  (T442b/T651x/T651w "no Acceptance section", T442b paths note), none from
  this change.
- `taskctl changes T651w`: exit 0, stages exactly the two changed files
  plus the report.
- Mutation: removing the two `qa_ast_all` lines in the snapshot brings back
  FAIL 2 (native + native-O1, `AX_TARGET_UNSUPPORTED_OP` on
  `@link("kernel32")`), interp still PASS, exit 1; list restored
  byte-identical (`cmp` clean).

## Notes
- Impl's wider affected-dir count (117 total) vs the exact named-id count
  here (84) is a filter-scope difference, not a discrepancy in outcomes:
  0 FAIL either way.
- Out-of-scope classes (obj_link_driver e2e, std/num, bootstrap, panic_hook,
  tls_clobber) remain with T651x/T442b as the report states.

VERDICT: PASS round=0
