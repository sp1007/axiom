# T558w QA round 0

Gate in snapshot `build-snap-T558w` (branch `muse`, Linux, python3 -j2):
- FIXED-POINT (O1) OK `21a901a9…` (axiomc2 == axiomc3, seeded B==C, --low-memory).
- taskgate exit 0: axtest TOTAL 761 PASS 666 FAIL 0 SKIP 95, BASELINE OK,
  archcheck 512 files clean, memgate PASS, WEAK-NATIVE 0 in task tests.
- Targeted `array_pattern move_out_view agg_arg_copies/struct_with_array_field
  derive_bodies/qa_derive_edges interp_big_args`: TOTAL 89 PASS 85 FAIL 0
  SKIP 4 windows-only, WEAK-NATIVE 0. The 6 CI-red files pass unchanged.
- Smoke TOTAL 58 PASS 53 FAIL 0 SKIP 5; archcheck clean;
  `axiom0_parse_check.py` AXIOM0-PARSE OK; `taskctl changes` exit 0.
- Harness: 1 pre-existing environment problem (`core.hooksPath=/dev/null`).

Adversarial: non-exhaustive array-pattern match still rejected
`AX_PAT_NON_EXHAUSTIVE`; new `qa_exhaust_big.ax` (enum with `[131072]u8`
payload beside array pattern on `[3]u8`) passes 3/3 modes. Mutation of its
stdout expectation FAILs 3/3, byte-identical restore passes again.

Not verified on Linux: 4 windows-only legs and full ci_hosted subset —
CI Windows/Linux on push decides. Accept needs `--include-unlisted` for
`tests/run/array_pattern/qa_exhaust_big.ax`.

VERDICT: PASS round=0
