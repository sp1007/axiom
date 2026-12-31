# T655x — KCFI hash refused by the Machine IR verifier (ci_fix, round 0)

## Summary
The KCFI type hash is a `u32`, but both `X64_MI_KCFI_CHECK` emission
sites in `compiler/target/x64/isel.ax` stored it zero-extended
(`kh as i64`). For any function type whose hash is at or above
0x80000000 the immediate fell outside the signed 32-bit range of
`OP_X64_KCFI_R_I32` (`OC_IMM_S32`), so the Machine IR verifier
refused valid code (`mverify failed ... code 208: immediate out of
range`) and the Windows hosted subset went red at T655. Both sites
now store the bit pattern: `(kh as i32) as i64`. The emitted hash is
unchanged (`imm as u32` in `frame.ax`, per the reviewer).

## OC_IMM_S32 audit
Other descriptors using `OC_IMM_S32` (`OP_X64_MOV_RI32`,
`OP_X64_ALU_R_I32`, `OP_X64_ADC_R_I32`, `OP_X64_CMP_R_I32`,
`OP_X64_MOV_M_I32`, `OP_X64_SUB_RSP_I32`, `OP_X64_UDIV128`,
`OP_X64_ATOMIC_LOOP_M_R_I`, `OP_X64_INLINE_ASM`, `OP_X64_FP_EXPAND`)
take signed ALU/stack immediates already range-checked during
instruction selection, or small packed values (`msg_len`, flag
words). KCFI was the only unsigned 32-bit operand. The verifier was
not widened.

## Test
New `tests/run/hardened/kcfi_hash_sign_boundary.ax` calls through
`fn(i32) -> i32` (hash 0x48cae3b9, below 0x80000000) and
`fn(i64, i64) -> i64` (hash 0xcb5e58c0, at or above 0x80000000);
both hashes are stated in the test comment so the boundary case
cannot silently disappear. Flags `--hardened
--stack-protector=none`, so unlike the older hardened tests it also
runs native on Linux; `group: run` already includes it in both
hosted subsets, so `tests/ci-hosted-linux.list` needed no edit.

## Verification (snapshot build-snap-T655x, Linux, -j 2)
- Stage-3 build `--low-memory`: FIXED-POINT (O1) OK,
  sha256 `c1f969fc…`.
- Targeted `run/hardened`: TOTAL 16, PASS 7, FAIL 0, SKIP 9
  (windows-only native legs of the older hardened tests, not PASS),
  WEAK-NATIVE 0. The new test passes interp, native and native-O1.
- Smoke: TOTAL 59, PASS 54, FAIL 0, SKIP 5 windows-only.
- archcheck: 518 files, 0 violations.
- `ci_hosted.py --check --list-file tests/ci-hosted-linux.list`: OK.
- `axiom0_parse_check.py --root build-snap-T655x`: OK.
- harness_check: only the pre-existing environment problem
  `core.hooksPath=/dev/null`.

## Not verified
- Windows CI leg (the failing one) — decided by CI after push; the
  reviewer already tried this exact fix on Windows at a9bfacae and
  all 27 hardened/KCFI results passed.
- Full taskgate — QA stage.
- No old tests, goldens, baselines or thresholds changed; no new
  windows-only entries.

## Files changed
- compiler/target/x64/isel.ax
- tests/run/hardened/kcfi_hash_sign_boundary.ax
- _workspaces/reports/T655x-report.md

STATUS: COMPLETE round=0
