# T664 report — E16.3 AArch64 Linux conformance suite

Created `tests/conformance/p16/e16_3_aarch64_linux` with an oracle
covering: encoding/ELF golden probe (real encode + elf_aarch64 +
link.elf_aarch64 modules, relocations/veneers/GOT-PLT), AAPCS64/isel
probe (classification, HFA, sret X8, callee-saved, frames, atomics,
verify_mc), each --interp/-O0/-O1 byte-identical; differential program
interp vs x86_64 native -O0/-O1; aarch64-linux artifact leg.

Verification (snapshot build-snap-T664, Linux, -j2): stage-2 build
FIXED-POINT OK; targeted conformance 1/1 PASS --no-cache WEAK-NATIVE 0;
smoke 51 PASS/0 FAIL/5 skip windows-only; axiom0_parse_check OK.
NOT-CHECKED (printed by oracle, not a pass): aarch64-linux native
codegen not available yet in driver (AX_TARGET_UNSUPPORTED_OP), so no
EM_AARCH64 artifact and no qemu-aarch64 execution (also not installed).
Full taskgate/reqcov/harness left to QA.

## Files changed
- tests/conformance/p16/e16_3_aarch64_linux/e16_3_conformance.test
- tests/conformance/p16/e16_3_aarch64_linux/e16_3_conformance_oracle.py
- tests/conformance/p16/e16_3_aarch64_linux/programs/differential.ax.in
- tests/conformance/p16/e16_3_aarch64_linux/README.md
- _workspaces/reports/T664-report.md

Round 1 (QA FAIL fix): oracle now runs
tests/encode/aarch64/a64_as_diff.py as its first leg — every encoder
form compared against a real assembler (aarch64-linux-gnu-as/clang)
or stored reference words, requiring "N checked 0 wrong" +
A64-AS-DIFF-OK, independent of probe goldens. Mutation proof in
snapshot: flipping FP2 base 0x1E200800->0x1E200C00 makes targeted
FAIL via [a64-as-diff] (fmul want 1e630841 got 1e630c41); restored
byte-identical. Pre-T663a encoder cannot be replayed directly (API
changed, missing a64_enc_fcmp_zero). Verification snapshot -j2:
targeted 1/1 PASS --no-cache WEAK-NATIVE 0; smoke 54 PASS/0 FAIL/5
skip windows-only; archcheck 534 files 0 violations;
axiom0_parse_check OK; taskctl changes rc=0. NOT-CHECKED unchanged:
no aarch64-linux artifact/qemu, Windows leg.

STATUS: COMPLETE round=1
