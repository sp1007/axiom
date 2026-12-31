# T656 report — E16.1 TargetDesc / IsaTable / Legalizer / verify_mc conformance suite

## Summary
Created `tests/conformance/p16/e16_1_target_desc` certifying SPEC-81
(AXS-TGTD-001..053) with four legs, judged on observable behaviour:

- Table probe (`e16_1_probe.ax.in`): real `compiler.target.desc`,
  `compiler.abi.table`, `compiler.target.isa` and
  `compiler.backend.verify_mc` modules bundled and run under `--interp`,
  `-O0 --verify-each`, `-O1 --verify-each` with byte-identical stdout.
  Assertions stated from SPEC-81 independently of the tables: register
  overlap symmetry/reflexivity/disjointness, subregister implication,
  reserved registers (x64 RSP, AArch64 SP/XZR/X18, RISC-V x0/sp),
  caller/callee-saved disjointness for every `CallConvDesc` row,
  registry round-trip and unknown-triple rejection, `TargetFingerprint`
  stability plus target/feature sensitivity, feature closure /
  baseline-lock / conflict / unknown codes, legalizer classification
  (checked-div pre-check panic, strict-FP FMA split vs explicit FMA,
  wasm atomic reject without `+atomics`, over-wide volatile reject,
  unknown-op reject, atomic/volatile effect flags), and verifier
  negatives (missing feature, wrong register class, reserved register,
  unallocated vreg, immediate range, unsupported wasm atomic) with
  `verify_mc_may_encode` agreeing on every case.
- Differential programs (`programs/semantics|effects|panic_overflow`):
  `--interp` against native `-O0`/`-O1`/`-O2`/`-Oz`, exit code and
  stdout bytes identical — scalar/128-bit/float semantics under regalloc
  pressure, atomics + strict FP, checked-overflow panic staying a panic
  in every profile.
- Stage serialization: `inspect --emit=lir` and `--emit=mc` deterministic
  across two runs and non-empty.
- Clean rejections: unknown `--target` and unknown `--target-feature`
  fail with a diagnostic and leave no output artifact.
- `README.md` maps AXS-TGTD-001..053 to suite leg / delivering task /
  NOT-CHECKED.

## Finding
`-Oz` is not implemented in the driver: `build -Oz` is rejected as
`unknown option '-Oz'` (measured in the snapshot). The oracle prints
`E16-1 NOT-CHECKED -Oz ...` for those legs instead of silently
substituting another profile (the e15_7 oracle's fallback). Profile
invariance is therefore proven for `-O0`/`-O1`/`-O2` only; `-Oz`
invariance remains open until the driver accepts the flag. No compiler
change was made (out of scope for T656, paths are tests-only).

## Verification (snapshot build-snap-T656, Linux, -j 2)
- Stage-3 build: `FIXED-POINT (O1) OK` sha256 `c5979d45…`.
- Targeted: `axtest --filter conformance/p16/e16_1_target_desc` —
  TOTAL 1 PASS 1 FAIL 0 SKIP 0, WEAK-NATIVE 0.
- Smoke: TOTAL 59 PASS 54 FAIL 0 SKIP 5 (windows-only, not counted PASS).
- `tools/archcheck.py`: 519 files, 0 violations.
- `tools/axiom0_parse_check.py --root build-snap-T656`: OK. (No
  compiler/std sources changed; run per brief anyway.)

## Not verified
- Full taskgate / `reqcov.py --strict` / `harness_check.py`: QA leg.
- Windows-host execution and native Windows differential legs.
- Cross-target native execution (AArch64/RISC-V/Wasm): table-level only.
- `--emit=mc-explain` (AXS-TGTD-046) and encode/decode round-trip (035).
- `-Oz` profile invariance (finding above).

## Files changed
- tests/conformance/p16/e16_1_target_desc/README.md
- tests/conformance/p16/e16_1_target_desc/e16_1_conformance.test
- tests/conformance/p16/e16_1_target_desc/e16_1_conformance_oracle.py
- tests/conformance/p16/e16_1_target_desc/e16_1_probe.ax.in
- tests/conformance/p16/e16_1_target_desc/programs/semantics.ax.in
- tests/conformance/p16/e16_1_target_desc/programs/effects.ax.in
- tests/conformance/p16/e16_1_target_desc/programs/panic_overflow.ax.in
- _workspaces/reports/T656-report.md

STATUS: COMPLETE round=0
