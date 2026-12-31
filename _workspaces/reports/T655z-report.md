# T655z report — CI red at T655

## Root cause
The Machine IR verifier added by T655 translated scalar lane insert
(`X64_MI_VEC_INSERT` with the lane value in a GPR) as a vector-register
operand, so valid code (`run/derive_bodies/member_kinds.ax` native/native-O1)
was rejected with `AX_ICE_INTERNAL` mverify register class in `lanes`.

## Fix
- Two new ISA rows `OP_X64_VEC_INSERT_R_GPR` / `OP_X64_VEC_INSERT_SSE41_R_GPR`
  (XMM read-modify-write dst, GPR lane source); ISA table 163 → 165 rows,
  lookup/select/validate bounds updated.
- `vmc_translate` in `compiler/backend/session.ax` picks the GPR form when
  the insert source is not a vector register; the float form (from XMM1)
  keeps the existing rows. The verifier itself is not weakened.
- Guard tests: `session_verify_mc_probe` covers the scalar lane insert
  forms; `isa_table_probe` updated for the new row count.

## Verification (snapshot build-snap-T655z, Linux, python3 -j2)
- Stage-3 build: FIXED-POINT (O1) OK, axiomc2 == axiomc3
  sha256 ab0c674c6deb5630… (8395912 bytes).
- `member_kinds isa_table session_verify_mc`: TOTAL 5 PASS 5 FAIL 0,
  WEAK-NATIVE 0.
- `derive_bodies isa_table verify_mc isel`: TOTAL 136 PASS 129 FAIL 4
  SKIP 3; the 4 FAIL are `mc/isel/cdriver_abi*.test` "cannot execute
  build/tests/ct_mc_isel_cdriver_abi*" — the C-driver binary is absent in
  the snapshot (environment, not this change; not in baseline either).
- Smoke: TOTAL 59 PASS 54 FAIL 0 SKIP 5 (windows-only).
- archcheck: 518 files, 0 violations.
- `axiom0_parse_check.py --root build-snap-T655z`: AXIOM0-PARSE OK.
- Hosted subset: `ci_hosted.py --list-file tests/ci-hosted-linux.list`
  refused to run: `run/target_desc/target_desc.test` recorded at 128 s
  (> 120 s) needs an `exclude:` line in `tests/ci-hosted-linux.list`,
  which is outside this task's paths — pre-existing, unrelated to the
  verifier fix; recorded here for the architect/QA. Full hosted subset
  and the Windows bootstrap leg remain unverified locally; CI decides.

## Files changed
- compiler/backend/session.ax
- compiler/target/isa/mod.ax
- tests/mc/isa_table/isa_table_probe.ax.in
- tests/selfhost/backend/session_verify_mc_probe.ax.in
- _workspaces/reports/T655z-report.md

STATUS: COMPLETE round=0
