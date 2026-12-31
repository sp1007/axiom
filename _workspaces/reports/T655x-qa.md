# T655x QA — round 0

Gate in snapshot `build-snap-T655x` (branch `muse`, Linux, `-j 2`,
compiler `build-t655x/axiomc2`; snapshot files byte-identical to the
main tree for both changed files). Fixed point re-checked:
`axiomc2 == axiomc3`, sha256 `c1f969fc…`, matching the report.

## Checks
- taskgate (`--task T655x`, changed = isel.ax + new test): exit 0 —
  TOTAL 247, PASS 203, FAIL 0, SKIP 44, BASELINE OK, WEAK-NATIVE 0,
  archcheck 518 files 0 violations, memgate PASS (5 workloads).
- Targeted `run/hardened`: TOTAL 16, PASS 7, FAIL 0, SKIP 9
  (windows-only native legs of older hardened tests, not PASS),
  WEAK-NATIVE 0. New test passes interp, native and native-O1.
- Smoke: TOTAL 61, PASS 56, FAIL 0, SKIP 5 windows-only.
- `axiom0_parse_check.py --root build-snap-T655x`: OK.
- `taskctl changes T655x`: exit 0, exactly the 2 files + report.
- harness_check: only the pre-existing environment problem
  `core.hooksPath=/dev/null`.
- Adversarial: both `X64_MI_KCFI_CHECK` emission sites are the only
  ones in isel.ax and both now store `(kh as i32) as i64`;
  `frame.ax` emits `imm as u32`, so the bit pattern is unchanged.
  `--emit=lir` on the new test confirms the stated hashes:
  `fn(i32) -> i32` = 0x48cae3b9 (below 0x80000000),
  `fn(i64, i64) -> i64` = 0xcb5e58c0 (at or above). OC_IMM_S32
  descriptor list spot-checked against the report's audit — KCFI is
  the only unsigned-32 operand; verifier not widened.
- Mutation: expected stdout `21 35` -> `21 36` in the snapshot test
  gives FAIL 3/3 modes; restored byte-identical, green 3/3 again.

## Not verified
- Windows CI leg (the originally failing hosted subset) — decided
  by CI after push; reviewer already tried this exact fix on
  Windows at a9bfacae (27 hardened/KCFI results passed). Acceptance
  item "CI green on Windows and Linux" is therefore pending CI,
  per the no-wait rule; everything locally checkable passes.

VERDICT: PASS round=0
