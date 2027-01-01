# T664b report

Fixed ZIP/UZP/TRN base (`0x4E000800`, was carrying rn=1), enabled
TRN .2D and ADD/SUB/CMEQ .2D in encoder and plan (MUL/bitwise .2D
still rejected), and carried PAC order in `A64HardenedPlan` as packed
prologue/epilogue step sequences: PACIASP at entry before frame setup
and LR store (no BTI C for call-only entries, BTI J/JC still first for
jump entries), AUTIASP after LR load and SP restore, before RET.
SPEC-83 is outside this task's paths, so the spec sentence still needs
an architect edit; the order is stated in the plan comment and tested
as a sequence in the aarch64_asm probe.

`a64_as_diff.py` now covers every `pub fn a64_enc_*` (vector, LD1/ST1,
permute, EXT, BSL, hints, SP adjust, word bytes) with even/odd
register fields differing, and fails when a new encoder has no
comparison entry (verified by adding a fake encoder in the snapshot:
exit 1 naming it). Plan/encoder agreement for all ops × lane widths
is checked in the aarch64_simd probe.

Verification (snapshot build-snap-T664b, Linux, -j2, clang
aarch64 +pauth+bti as reference; GNU as not in VM):
- a64_as_diff: 875 checked 0 wrong, A64-AS-DIFF-OK; stored words regenerated
- targeted encode/aarch64 + lir/aarch64_simd + run/aarch64_asm: 4/4 PASS --no-cache, WEAK-NATIVE 0
- smoke: 55 PASS / 0 FAIL / 5 skip windows-only
- archcheck: 534 files, 0 violations
- axiom0_parse_check: OK
Not checked: Windows leg, GNU as itself, QEMU/hardware, axiom0 build on bundle.

## Files changed
- compiler/target/aarch64/encode/mod.ax
- compiler/target/aarch64/isel/mod.ax
- tests/encode/aarch64/a64_as_diff.py
- tests/encode/aarch64/a64_as_diff.test
- tests/encode/aarch64/a64_as_words.txt
- tests/lir/aarch64_simd/aarch64_simd_probe.ax.in
- tests/run/aarch64_asm/aarch64_asm_probe.ax.in
- _workspaces/reports/T664b-report.md

STATUS: COMPLETE round=0
