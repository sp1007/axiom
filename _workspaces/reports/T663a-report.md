# T663a report — AArch64 encoder vs GNU as (round 0)

Reproduced with the reviewer's comparison (clang `--target=aarch64-linux-gnu
-march=armv8.3-a` locally, since this VM has no `aarch64-linux-gnu-as`):
**603 checked, 54 wrong**, matching the review. After the fix the same
603 forms have only the 2 intentional differences of the old script, which
called `a64_enc_fcmp(...,31)` for compare-to-zero; that is now the separate
`a64_enc_fcmp_zero`, and register 31 stays an ordinary FP register.

## Fixes in `compiler/target/aarch64/encode/mod.ax`
- `a64_enc_neon_fp3`: FSUB base `0x4EA0D400`, FMUL base `0x6E20DC00`
  (was encoding `faddp`/`fmulx`); sz bit 22 added on top for `.2D`.
- `a64_enc_ccmp_reg/_imm`: base `0x3A400000`/`0x3A400800`, op bit 30 set
  only for CCMP (was already set, so CCMN encoded as CCMP).
- `a64_enc_fmadd`: FNMADD/FNMSUB set `o1` bit 21, not type bit 23.
- `a64_enc_fcmp` register form unchanged; new `a64_enc_fcmp_zero`
  (Rm=0, op2 bit 3).
- `a64_enc_atomic_single` LDAPR: base `0x38A0C000 | size<<30`, no Rt2
  field (was encoding `ldar`).
- `a64_encode_bitmask`: periodicity is checked over the operand width
  (32 bits for `sf=false`), so 32-bit logical immediates encode.
- `a64_enc_ldst_unsigned/_imm9/_reg`: integer size 4 opc 3 and size 8
  opc 2/3 are refused (prfm/unallocated), in all three forms.

The T664a WIP appended at the end of `encode/mod.ax` (LD1/ST1, permute,
EXT, BSL, PAC/BTI hints) was not touched; snapshot/accept must keep the
two tasks' hunks apart.

## Test
`tests/encode/aarch64/a64_as_diff.py` + `.test` + `a64_as_words.txt`:
the reviewer's 603 forms plus extra registers (0, 15, 30, 31) and
immediate limits per form — **692 checked, 0 wrong**. It assembles with
`aarch64-linux-gnu-as` or `clang --target=aarch64-linux-gnu` when present
and then also requires the stored `a64_as_words.txt` to match the
assembler, so the fallback table cannot go stale; with neither tool it
compares against the stored words.

Acceptance item "add the same comparison to T679" edits that task's file,
which is outside this task's paths — architect to add one line to T679
requiring the RISC-V encoder comparison against a real assembler with
stored words, mirroring `a64_as_diff.py`.

## Verification (snapshot `build-snap-T663a`, Linux, `-j 2`)
- Targeted `encode/aarch64` 2/2 PASS `--no-cache`, WEAK-NATIVE 0
  (existing probe + new `a64_as_diff.test`: 692 checked, 0 wrong).
- Smoke 54 PASS / 0 FAIL / 5 skip windows-only.
- archcheck 534 files, 0 violations.
- `axiom0_parse_check --root build-snap-T663a` OK.
- Not verified: Windows leg, GNU as itself (clang integrated assembler
  used here; the test prefers GNU as when present), `axiom0 build` on
  the bundle (encode module is not in the Windows bundle; no new pointer
  bindings added).

## Files changed
- compiler/target/aarch64/encode/mod.ax
- tests/encode/aarch64/a64_as_diff.py
- tests/encode/aarch64/a64_as_diff.test
- tests/encode/aarch64/a64_as_words.txt
- _workspaces/reports/T663a-report.md

STATUS: COMPLETE round=0
