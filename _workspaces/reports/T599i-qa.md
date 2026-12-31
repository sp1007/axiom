# T599i QA

## Round 0
Snapshot `build-snap-T599i`, branch `muse`, Linux, `python3 -j 2`.
Report last line `STATUS: COMPLETE round=0`.

- `taskctl.py changes T599i`: exit 0, exactly the 6 listed files + report.
- `tools/taskgate.py --task T599i -j 2`: exit 0. axtest TOTAL 1048,
  PASS 942, FAIL 0, SKIP 106 (windows-only, not PASS), BASELINE OK,
  WEAK-NATIVE 0 in the task's own tests; archcheck clean (519 files);
  smoke-check OK; memgate PASS 5 workloads.
- `tests/conformance/p15` (MIR shape changed): TOTAL 194, PASS 178,
  FAIL 0, SKIP 16 windows-only, WEAK-NATIVE 0.
- Smoke: TOTAL 61, PASS 56, FAIL 0, SKIP 5 windows-only.
- archcheck: 519 files, 0 violations. `axiom0_parse_check.py`: OK.
- `harness_check.py`: only the 3 pre-existing problems (T559y/T559z no
  Acceptance, hooksPath=/dev/null), none in this change set.
- Adversarial (own program, interp): `match` on `[40]R` with a failing
  guard arm then `[x, .., y]`, bindings moved to locals — all 40 elements
  dropped exactly once, order bindings reverse (39, 0) then remainder
  1..38; the same program at `[4]R` (below the pieces threshold) gives
  the same relative order, so pieces did not change drop order.
- Mutation: `pieces_big.ax` expectation `stdout: ok` -> `no` FAILs 3/3
  modes; restored byte-identical (`cmp`), green 3/3 again.

Not verified locally: Windows native legs (`pieces_unwind.ax` is
`// target: x86_64-windows`, `--panic unwind` unsupported on Linux) —
CI decides. Async/gen large-array pattern across await keeps the
per-element tree by design (report).

## Files changed
- _workspaces/reports/T599i-qa.md

VERDICT: PASS round=0
