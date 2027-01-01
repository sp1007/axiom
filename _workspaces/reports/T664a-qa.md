# T664a QA round 0

Gate in snapshot `build-snap-T664a` (Linux, `-j 2`, compiler
`../build/axiomc2` because the snapshot has no own build; modules not
wired into the driver):

- Targeted `lir/aarch64_simd` + `run/aarch64_asm` `--no-cache`:
  PASS 2/2, WEAK-NATIVE 0.
- Smoke: TOTAL 61 PASS 56 FAIL 0 SKIP 5 (windows-only, not PASS).
- archcheck: 534 files, 0 violations.
- `axiom0_parse_check --root build-snap-T664a`: OK.
- memgate (small): PASS 5 workloads.
- harness: 9 problems, all pre-existing/other tasks (T559y/z,
  T564y/z front-matter, hooksPath).
- taskgate: TOTAL 236 PASS 196 FAIL 4 SKIP 36 — the 4 fails are
  `linux_c_abi` (sysv_runtime, weak_common, linux_c_abi,
  output_names), the known stale-compiler artifact seen in earlier
  QA rounds; T664a modules are not driver-wired and cannot cause
  them. Recorded, not hidden.
- `taskctl changes` refused only because
  `compiler/target/aarch64/encode/mod.ax` lies in running T663a
  paths; accept after T663a or with `--allow-unlisted`.

Adversarial, independent: assembled the probe's NEON/PAC/BTI forms
with clang `--target=aarch64-linux-gnu
-march=armv8.5-a+pauth+bti` and compared words — LD1/ST1 (incl.
post-index by register), ZIP1/ZIP2/UZP1/UZP2/TRN1/TRN2, EXT, BSL,
DUP, ADD/FADD/FMUL vector, BTI C/J/JC, PACIASP/AUTIASP,
PACIBSP/AUTIBSP all match the probe expectations. Illegal forms
(MUL .16B/.2D, bitwise above .16B, FP below .4S/without +fp,
TRN .2D, EXT/BSL above .16B, no NEON feature, x31/v32 constraints,
clobber sp, hardened without feature) are rejected in the probes,
never substituted.

Mutation: probe expectation `0x4C407000` -> `0x4C407001` gives FAIL
1/1; restored byte-identical.

Not verified: driver wiring (`--hardened`, V128 dispatch),
qemu-aarch64 execution, Windows leg, `axiom0 build` on the bundle
(no new pointer bindings added).

VERDICT: PASS round=0
