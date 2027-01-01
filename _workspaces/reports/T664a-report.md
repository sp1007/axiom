# T664a report — AArch64 NEON V128, ARM64 asm constraints, PAC/BTI

## Summary
NEON V128 lowering plan (`a64_neon_plan` in
`compiler/target/aarch64/isel`): ADD/SUB/MUL/AND/ORR/EOR/BIC/CMEQ,
FADD/FSUB/FMUL/FDIV, LD1/ST1, DUP, ZIP1/2, UZP1/2, TRN1/2, EXT, BSL
with arrangement (.16B/.8H/.4S/.2D) and encoder family/kind.
Illegal forms are rejected, never substituted: MUL .16B/.2D,
bitwise above .16B, FP below .4S or without +fp, TRN .2D, EXT/BSL
above .16B, any NEON op without the NEON feature bit.

Encoder (`compiler/target/aarch64/encode`): LD1/ST1 single-register
(no post-index / post by total size / post by register),
ZIP/UZP/TRN permute, EXT, BSL, and PAC/BTI hint words
(BTI C/J/JC, PACIASP/AUTIASP, PACIBSP/AUTIBSP). Unknown hint kinds
error instead of emitting a NOP.

ARM64 `unsafe asm(...)` constraints (`a64_asm_parse_constraint`):
x0..x30, w0..w30, v/q/d/s/h/b 0..31, sp, cc, xzr/wzr, plus
`a64_asm_is_memory`; x31/v32/leading-zero/unknown names rejected.
Clobber legality rejects clobbering sp.

Hardened plan (`a64_hardened_plan`): under `--hardened`, BTI C/J/JC
by entry reachability with +bti, PACIASP/AUTIASP pair for non-leaf
functions with +pauth; hardening requested with neither feature is
rejected rather than emitting NOP hints and claiming protection.

## Verification (Linux, -j2, snapshot build-snap-T664a)
- Targeted `lir/aarch64_simd` + `run/aarch64_asm` via axtest
  `--no-cache`: PASS 2/2, WEAK-NATIVE 0. Oracles bundle the real
  isel+encode modules and run probes under `--interp`,
  `-O0 --verify-each`, `-O1 --verify-each` byte-identical.
  Reference words from clang `--target=aarch64-linux-gnu
  -march=armv8.5-a+pauth+bti` (LD1/ST1, ZIP/UZP/TRN, EXT, BSL,
  DUP, ADD/FADD/FMUL vector, BTI/PAC hints).
- Smoke: TOTAL 59 PASS 54 FAIL 0 SKIP 5 (windows-only).
- archcheck: 534 files, 0 violations.
- `axiom0_parse_check --root build-snap-T664a`: OK.

## Not verified / limits
- Driver wiring: `--hardened` flag plumbing and V128 LIR-to-plan
  dispatch in the full pipeline are outside this task's paths;
  plans/encoders are consumed by the existing isel/encode surface.
- No qemu-aarch64 run (not installed); encoding checked against
  clang reference words, PAC/BTI sequence validity at plan level.
- Windows leg and full taskgate are QA/CI.
- `axiom0 build` on the bundle not run here (parse check only);
  no new pointer bindings were added.

## Files changed
- compiler/target/aarch64/encode/mod.ax
- compiler/target/aarch64/isel/mod.ax
- tests/lir/aarch64_simd/aarch64_simd.test
- tests/lir/aarch64_simd/aarch64_simd_oracle.py
- tests/lir/aarch64_simd/aarch64_simd_probe.ax.in
- tests/run/aarch64_asm/aarch64_asm.test
- tests/run/aarch64_asm/aarch64_asm_oracle.py
- tests/run/aarch64_asm/aarch64_asm_probe.ax.in
- _workspaces/reports/T664a-report.md

Note: taskctl changes REFUSED only because encode/mod.ax lies in running T663a paths; accept after T663a or with --allow-unlisted.

STATUS: COMPLETE round=0
