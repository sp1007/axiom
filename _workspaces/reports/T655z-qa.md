# T655z QA — round 0

Gate in snapshot `build-snap-T655z` (branch `muse`, Linux, python3 -j2):

- Targeted `member_kinds isa_table session_verify_mc`: TOTAL 5 PASS 5 FAIL 0 SKIP 0, WEAK-NATIVE 0. `member_kinds` native/native-O1 no longer rejected by the Machine IR verifier (`lanes` line correct).
- Smoke: TOTAL 59 PASS 54 FAIL 0 SKIP 5 (windows-only).
- archcheck: 518 files, 0 violations.
- `axiom0_parse_check.py --root build-snap-T655z`: AXIOM0-PARSE OK.
- `taskctl changes T655z`: exit 0, exactly the 4 code/test files + report.
- harness_check: 1 pre-existing environment problem (`core.hooksPath=/dev/null`), unrelated.
- Fix inspected: two ISA rows `OP_X64_VEC_INSERT_R_GPR` / `OP_X64_VEC_INSERT_SSE41_R_GPR` (XMM usedef + GPR64 use), `vmc_translate` picks GPR form for non-vector lane source; verifier not weakened.
- Mutation: changed expected `lanes` stdout in snapshot copy of `member_kinds.ax` → FAIL 3/3 modes; restored byte-identical (sha256 03e6fa8f…) → PASS 3/3.

Not verified locally: full hosted subset (pre-existing `target_desc` 128 s exclude-line issue outside task paths, noted in report) and Windows bootstrap leg — CI decides.

VERDICT: PASS round=0
