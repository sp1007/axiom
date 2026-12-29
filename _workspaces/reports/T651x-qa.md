# T651x QA — std/num AX_IO_WRITE_FAILED on Linux

## Round 0

Gate run independently in snapshot `build-snap-T651x` (Linux, python3, -j2):

- Diff: one file, `tests/std/num/num_oracle.py` — output binary renamed
  `<name>_<leg>_bin[.exe]` so it cannot collide with the staged package
  directory `<name>_<leg>` on extensionless Linux. No compiler/std change,
  no weakening; all three legs (interp, -O0, -O1) still run and must agree.
- `axtest --filter std/num --no-cache`: TOTAL 58 PASS 57 FAIL 0 SKIP 1,
  WEAK-NATIVE 0. Matches the impl report (before: 36 pass / 21 fail).
- Smoke: TOTAL 60 PASS 55 FAIL 0 SKIP 5. Archcheck: 511 files, 0 violations.
- Mutation 1 (expectation): `bits.test` stdout `OK bits` -> `OK mutated`
  gives FAIL 1/1; restored byte-identical.
- Mutation 2 (root cause): reverting the `_bin` suffix in the snapshot oracle
  reproduces the original failure exactly —
  `error[AX_IO_WRITE_FAILED]: cannot write .../bits_O0 (is it a directory...)`
  at build -O0; restored byte-identical. This confirms the fixture-collision
  diagnosis and that the compiler was correctly refusing to overwrite a
  directory.
- `taskctl changes T651x` exit 0, stages the report and the oracle only.
- Harness check reports 4 pre-existing problems (T442b paths/Acceptance,
  T651x/T651w missing `## Acceptance` heading in the architect-authored task
  files); none introduced by this change. Follow-up for the architect to
  normalise the task-file headings, not a blocker for this gate.

VERDICT: PASS round=0
