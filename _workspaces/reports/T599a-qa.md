# T599a QA

## Round 1

Gate in snapshot `build-snap-T599a` on branch `muse` (HEAD `a530138f`), Linux, `python3 -j2`.
Report last line `STATUS: COMPLETE round=1` verified.

### Checks and evidence
- Diff audit: intrinsic codes moved to a separate `Thir.expr_intrinsics` table
  (`compiler/types/types.ax`, init/release/free + accessors, re-exported in `types/mod.ax`);
  writers in `types/check/{items,calls}.ax`; intrinsic readers in
  `mir/lower/{calls,control,places}.ax`; variant readers in `mir/builder.ax`,
  `mir/lower/{places,rvalues}.ax` dropped the `< 256u32` / `>= 256u32` tests.
  `grep -rn "256u32" compiler/mir/builder.ax compiler/mir/lower/` — no matches.
  Remaining `expr_variants` readers audited by hand (SIMD shuffle selectors, ordering
  variant, struct-variant field count, const-eval field): all genuine variant/selector
  reads with no 256 test, none reads an intrinsic code.
- Fixed point: `python3 tools/build_axiomc.py --stage 3` in snapshot —
  `FIXED-POINT (O1) OK`, sha256 `9f3b0a666dd92d75…` (matches impl report).
- Taskgate: `python3 tools/taskgate.py --task T599a --compiler build/axiomc2
  --build-dir build --exclude-requires axiom0-internal -j 2` —
  `TOTAL 1018 PASS 915 FAIL 3 SKIP 100 XFAIL 0`, archcheck clean (512 files,
  0 violations), memgate PASS (corpus small, M2), WEAK-NATIVE 0 in the task's
  own/changed tests. The only 3 FAILs were the 3 modes of the QA adversarial test
  below, caused by a wrong expected-stdout order in the QA test itself (drop of the
  matched payload prints before the following newline; interp/native/native-O1 all
  agreed on the actual bytes). Expectation corrected; full taskgate not re-run after
  the one-line test fix — targeted re-run below covers the changed file.
- Targeted re-run after the fix: `axtest.py -j2 --compiler build/axiomc2
  enum_many_variants intrinsic` — `TOTAL 227 PASS 186 FAIL 0 SKIP 41 XFAIL 0`,
  WEAK-NATIVE 0. New tests 12/12 (big300, big2100, payload, qa_intrinsic_mix ×
  interp/native/native-O1), exact stdout.
- Adversarial test added by QA: `tests/run/enum_many_variants/qa_intrinsic_mix.ax` —
  variant index 257 (= 0x101, intrinsic-code-shaped) constructed, cast and compared in
  the same program as intrinsic methods `wrapping_add` / `count_ones`, plus payload
  variant `W258(D)` with droppable payload dropped exactly once. Passes all 3 modes.
- Mutation (native evidence): expected stdout `257` → `258` in the snapshot copy only —
  `TOTAL 3 PASS 0 FAIL 3`; restored byte-identical (sha256 `52764f7d…` both copies),
  re-run `TOTAL 3 PASS 3 FAIL 0`.
- `python3 tools/axiom0_parse_check.py --root build-snap-T599a` —
  `AXIOM0-PARSE OK: axiom0 reads the Windows compiler bundle`.
- `taskctl.py changes T599a`: REFUSED only for the QA-added test file not being in the
  impl report's `## Files changed` (listed under `## Files changed` below per QA
  protocol; accept needs `--include-unlisted` or equivalent). All impl files listed.
- Harness: 1 pre-existing environment problem (`core.hooksPath=/dev/null` in this VM),
  unrelated to the change.

### Not checked on Linux
- 41 windows-only intrinsic legs skipped in the targeted run (100 SKIP in taskgate);
  the Windows CI leg decides those. Skipped is not PASS.
- No old test, golden, baseline, threshold or `tests/windows-only.list` entry changed
  by this task (diff is compiler sources + new tests only). `big2100.ax` carries
  `// timeout: 60` (native build measured 11.8 s on this VM by impl).

### Findings
- None against the implementation. One QA-test expectation error, fixed above.

## Files changed
- tests/run/enum_many_variants/qa_intrinsic_mix.ax

VERDICT: PASS round=1
