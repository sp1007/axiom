# T655y QA — CI still red at T655z (Windows bootstrap)

Round 1, branch `muse` HEAD 2608ae9d, snapshot `build-snap-T655y`,
Linux, python3, -j 2. Impl report `STATUS: COMPLETE round=1`.

## Gate

- Targeted `--no-cache -j 2`
  (`target_desc isa_table verify_mc session_verify_mc legalizer
  member_kinds`): TOTAL 11 PASS 11 FAIL 0 SKIP 0, WEAK-NATIVE 0 —
  matches the report; `run/target_desc` green after the round-1
  abi/table conversion.
- Smoke `--smoke --no-cache -j 2`: TOTAL 57 PASS 52 FAIL 0 SKIP 5
  (windows-only, not PASS), WEAK-NATIVE 0.
- `tools/archcheck.py`: 518 files, 0 violations.
- `python3 tools/axiom0_parse_check.py --root build-snap-T655y`:
  `AXIOM0-PARSE OK`.
- `taskctl changes T655y`: exit 0, exactly the 8 code/test files in
  the report plus the report itself, all inside task paths.
- `harness_check.py`: only the pre-existing environment problem
  `core.hooksPath=/dev/null` (plus the optional guard-hook warning).
- No `u128`/`i128` type use remains in the changed compiler modules
  (`compiler/target/desc`, `compiler/target/isa`,
  `compiler/backend/verify_mc`, `compiler/backend/session.ax`,
  `compiler/abi/table`) or the changed probes: the only matches are
  explanatory comments recording why bundle modules must stay free of
  i128/u128 (frozen axiom0 has no such type) and the pre-existing
  `t_u128` interner field name in session.ax.

## Mutation check

In the snapshot only: changed the guard expectation
`MASK_X64_RFLAGS.hi != 0x100u64` to `0x101u64` in
`tests/mc/isa_table/isa_table_probe.ax.in` → `isa_table` FAIL
(rc=90, TOTAL 1 FAIL 1). Restored byte-identical (sha256
`ace55e1f…` before and after) → PASS again. The Mask128 guard test
is live, not vacuous.

## Not verified locally

- The real Windows CI bootstrap leg (no Windows host here):
  stage-1 compiling stage 2, the Windows fixed point and the Linux
  cross compiler remain for CI to prove, as the report states.
- Full taskgate / full hosted subset were not run in this QA round;
  the targeted set, smoke, archcheck and axiom0 parse check above
  are the gate for this ci_fix.

VERDICT: PASS round=1
