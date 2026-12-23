# T528b report — an attribute integer is not an intrinsic code

## What was wrong
`mb_is_intrinsic_fn` (`compiler/mir/builder.ax`) treated any attribute with one integer argument as an intrinsic marker
when the low 32 bits decoded in the intrinsic table. The attribute name was not read. Such a function got no MIR body.
`@align(256|2048|4096)` and many `@at` addresses (also above 4 GiB, after the cut) hit it.

## Change
`compiler/mir/builder.ax`:
- The integer is a code only for `@intrinsic(..)` and `@lang(..)`; the name is resolved by the new `mb_attr_name`, which
  `mb_has_intrinsic_attr` now uses too (same resolution: interned name, else span text).
- `@intrinsic`: compared in full width (`mb_is_intrinsic_code`). The upper 32 bits must be zero or the descriptor's
  builtin type, which is the form `annotate_intrinsic_item` writes.
- `@lang`: only the two values the compiler itself writes for a host intrinsic (`mb_is_host_lang_code`): the thread
  marker `36 << 8`, or the packed code of the function's own name. This is narrower than "any decodable integer".
- `mb_fn_name_sv` factors out the function-name lookup that was inline in `mb_is_intrinsic_fn`.

Decision: for `@lang` I did not keep "any decodable code". Every integer `@lang` argument that the type checker honours is
one it wrote itself (`annotate_intrinsic_item`), except the literal `36 << 8`, which is still accepted.

## Other uses of an attribute integer
- `compiler/mir/builder.ax`: `mb_is_intrinsic_fn` was the only reader. `mb_scan_attrs_target_features` reads only string
  arguments; the `constant_time` / `secret` helpers read only names. The `@at` address at the item-placement site comes
  from the constant table, not from an intrinsic decode.
- Outside the task paths, read only: `compiler/lir/builder.ax` compares a `@lang` integer with `36 << 8` in full width,
  gated by name. `intrinsic_attr_code` / `intrinsic_attr_builtin_ty` (`compiler/types/check/items.ax`) are gated by name;
  they do cut the value, but a user-written `@intrinsic(4294967552)` is rejected by `check`, `run --interp` and `build`
  with `AX_TYPE_UNKNOWN_INTRINSIC`, so there is nothing to file.

## Tests
- `tests/run/attr_int_fn/align_int_values.ax` (new; interp, native, native-O1; exit 119 and exact stdout):
  `@align(256|2048|4096)` functions, an impl method with `@align(256)`, a generic one, one used as a function value,
  and `@lang(4096)` on an ordinary function.
- `tests/link/fixed_addr_image/qa_image_int_addr_fn.test` + `intaddr` case in `qa_image_adversarial_oracle.py` (new): one
  raw image for each of the 11 low addresses of the task and `0x1_0000_1000`, `0x7_0000_2000`,
  `0xFFFF_8000_0000_1000`. A marker static 0x40 below the handler fixes the image start, and a unique constant in the
  body must be found at that address.
- `qa_image_low_addr_fn.test`: `xfail` line removed.

With the compiler built from HEAD (3529c31, `FIXED-POINT (O1) OK`):
- run test: `check` rc=0; `run --interp` panics `unresolved function call`; `build` gives
  `AX_LINK_UNDEFINED_SYMBOL: get_2147483648`.
- `lowfn`: FAIL (handler body missing, 88 bytes). `intaddr`: 14 of 14 addresses FAIL.

With the fixed compiler: the run test passes 3/3 modes; `lowfn` and `intaddr` pass.

## Build and gate
- Official build (`python tools/build_axiomc.py --out build`, HEAD da4fa09 + change): `FIXED-POINT (O1) OK`
  (`30c4358f9f8a3e91…`, 12951040 bytes), `STAGE0-GUARD OK`, no `WARNING` / `stage-1 stub reached` line in the log.
- The snapshot was refreshed afterwards to HEAD eef3e7a (board commits only) plus the `xfail` removal, then gated with
  that compiler: `python tools/taskgate.py --task T528b -j 2`, started with 4.6 GB commit free (relaxed rule).
- 509 ids (own 10, affected 474, smoke 37): `TOTAL 940 PASS 940 FAIL 0 SKIP 0 XFAIL 0`, `BASELINE OK`, failing ids none,
  archcheck 286 files 0 violations, MEMGATE PASS (5 workloads), WEAK-NATIVE 19 in the run and 0 in this task's tests,
  `TASKGATE T528b exit=0`.
- 14 selfhost ids are deferred by the gate to the periodic full run.

## Files changed
- compiler/mir/builder.ax
- tests/run/attr_int_fn/align_int_values.ax
- tests/link/fixed_addr_image/qa_image_adversarial_oracle.py
- tests/link/fixed_addr_image/qa_image_int_addr_fn.test
- tests/link/fixed_addr_image/qa_image_low_addr_fn.test
- _workspaces/reports/T528b-report.md

STATUS: COMPLETE round=0
