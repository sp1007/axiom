# T654z QA round 0

Gate in snapshot `build-snap-T654z` (branch `muse`, Linux, python3 -j2,
seed-A compiler `build/dir_seed_A_O1/axiomc_A`):

- After fix: targeted `target_desc` TOTAL 4 PASS 4 FAIL 0, WEAK-NATIVE 0.
- Before fix (reproduced by removing `--std-root` from the oracle in the
  snapshot): TOTAL 4 PASS 3 FAIL 1 —
  `AX_NAME_UNRESOLVED_IMPORT` on `use std.sync.atomic.Atomic`, exactly the
  CI failure. Restored byte-identical afterwards.
- Mutation: expected stdout `TARGET-DESC-PROBE-PASS` mutated →
  TOTAL 4 PASS 3 FAIL 1; restored byte-identical.
- Smoke: TOTAL 59 PASS 54 FAIL 0 SKIP 5 windows-only (WEAK-NATIVE 1 in
  smoke set, not in this task's tests).
- archcheck: 514 files, 0 violations.
- axiom0_parse_check: OK.
- harness_check: 1 pre-existing environment problem (`core.hooksPath`
  forced to `/dev/null` in this VM), unrelated to the change.
- `taskctl changes T654z`: exit 0.

Fix is minimal and correct: oracle passes `--std-root <root>/std` to the
interp run and both native builds; no test weakened, expected stdout
unchanged, no windows-only/baseline/golden changes.

Not verified on Linux: full hosted subset and the Windows leg — CI after
push decides.

VERDICT: PASS round=0
