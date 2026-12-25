# T599d — `'\u{0}'` and `'\x00'` have the value 0

## Cause and fix
`mb_token_u128_val` (`compiler/mir/builder.ax`) treated a decoded value of 0 as "not decoded" and read the source
text again with a second decoder (`mb_parse_char_sv`) that knew only the short escapes. The same "0 means unknown"
rule existed for integer tokens (same function) and for integer literals lowered at a float type
(`mb_float_lit_bits`). All three re-readings are removed: a `TOK_CHAR` token gives `char_val`, an integer token gives
`int_val` + `token_int_hi`. Now unused and deleted: `mb_parse_char_sv`, `mb_parse_u128_sv`, `mb_parse_int_sv`,
`mb_parse_pat_int`, `mb_hex_val`, `mb_is_hex_digit`, `mb_u128_mul_add_small`. The token and pattern helpers lost
their unused `MirBuilder` parameter.

Why the integer re-reading was not kept: the scanner decodes every integer, and literals built by the compiler
(`@derive`, typeck `make_int_literal`, intrinsic descriptors) set `int_val` but carry the span of other source text,
so reading that text for a value 0 was never proven equal. Byte literals (`b'\0'`) gave 0 only because the digit
parser stops at `b`.

## Test
`tests/run/char_zero/char_zero.ax` (interp, native, native-O1; exact stdout): each spelling as an expression, in a
`const`, a `static`, an array, a `comptime fn`, as a pattern next to `'u'` and `'x'` arms, and as the start of a
range pattern; byte and integer zero patterns. Before the fix (compiler without the change, comptime part cut out,
interp and native alike): `'\u{0}'` printed 117, `'\x00'` printed 120, their patterns and ranges took wrong arms.
After: 3 PASS.

## Verification (build-snap-T599d)
- `tools/build_axiomc.py`: `FIXED-POINT (O1) OK` (sha256 423197b2a22bef3a...), `STAGE0-GUARD OK`.
- Task gate (`tools/taskgate.py --task T599d -j 2`): exit 0; `TOTAL 932 PASS 932 FAIL 0`; archcheck clean; memgate PASS;
  0 WEAK-NATIVE in the task's own tests. 14 heavy selfhost ids are deferred by the gate to the periodic full run.

## Open questions
- None.

## Other places that were checked (not changed)
- `compiler/types/exhaust.ax` (`cv != 0 ? cv : iv`) and `compiler/backend/session.ax` `TOK_CHAR`: equal, because a
  `TOK_CHAR` token has `int_val == 0`.
- `compiler/backend/session.ax` (about line 1200), `TOK_INT` with `int_val == 0`: reads the source text again with
  `backend_parse_int_sv`. Equal for scanned tokens; same weakness as above for a compiler-built literal with value 0.
  Outside this task's `paths:`; candidate for a small follow-up.
- `bootstrap/axiom0` does not have the fault (`char_val` and `int_val` share a union); checked with a small program.
  No zero character literal of the affected spellings is used in `compiler/`.
- `tests/perf/memory/stage1_stubs.txt` still names `mb_parse_char_sv`, `mb_parse_int_sv`, `mb_parse_pat_int`. The
  list is allowed to be stale (`tools/bootstrap.py`); not edited (outside `paths:`, and modified by another task).

## Files changed
- compiler/mir/builder.ax
- tests/run/char_zero/char_zero.ax

## Status
STATUS: COMPLETE round=0
