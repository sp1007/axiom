# T599a report — variant index is not an intrinsic code

## What was done
- `compiler/types/types.ax`: new `Thir.expr_intrinsics: PtrU32Map` side table, apart from
  `expr_variants`; init in `thir_init`, freed in `thir_release_expr_tables` and `thir_free`;
  `thir_set_expr_intrinsic` / `thir_get_expr_intrinsic` accessors next to the variant ones.
  A variant index may be 256 or more, which is also the range of an intrinsic code
  (`idx << 8 | width`), so one table cannot hold both.
- Writers moved to the new table: `compiler/types/check/items.ax` (intrinsic function code),
  `compiler/types/check/calls.ax` (intrinsic method code, was a direct insert into
  `expr_variants`).
- Intrinsic readers switched to `thir_get_expr_intrinsic` (round 1, after architect unblock):
  `compiler/mir/lower/calls.ax` (`mb_try_build_intrinsic_call`),
  `compiler/mir/lower/control.ax` (intrinsic method call, `>= 256u32` test dropped),
  `compiler/mir/lower/places.ax` (callee and method intrinsic checks in `mb_expr_may_write`).
- Variant readers dropped the `< 256u32` / `>= 256u32` tests; presence in `expr_variants`
  now means variant: `compiler/mir/builder.ax` (variant construction),
  `compiler/mir/lower/places.ax` (call/method variant construction, `mb_is_unit_variant_value`),
  `compiler/mir/lower/rvalues.ax` (unit-variant operand). No `256u32` test remains in
  builder or the four lower files.
- `compiler/types/mod.ax`: re-export `thir_set_expr_intrinsic` / `thir_get_expr_intrinsic`.
- `tests/run/enum_many_variants/`: `big300.ax` and `big2100.ax` (unit enums, indices
  255/256/257/last, 257 = 0x101; construct, match, derived `==`, `as i64` cast,
  `Option<Big>`), `payload.ax` (300 payload variants, `V256(i32)`, `V299(G)` droppable
  payload dropped once). Exact stdout pinned. The unit enums derive `Copy, Clone` beside
  `PartialEq`: a cast of a non-Copy enum moves it (same for a 3-variant enum at HEAD),
  so the test needs Copy to reuse the value after `as i64`. `big2100.ax` carries
  `// timeout: 60`: its native build measures 11.8 s on this VM, just over the 10 s default.

## Verification (snapshot build-snap-T599a, Linux, -j2)
- Reproduced at HEAD with the seed compiler (round 0): `Big.V256` in a 300-variant enum
  segfaults `check` (rc 139); payload `Big.V299(7)` panics `unresolved function call`
  in `--interp`.
- `build_axiomc.py --stage 3`: FIXED-POINT (O1) OK, sha256 `9f3b0a66…`.
- Targeted `axtest.py -j2 enum_many_variants intrinsic`: TOTAL 224, PASS 183, FAIL 0,
  SKIP 41 (windows-only), WEAK-NATIVE 0. New tests 9/9 (interp/native/native-O1).
- Smoke: TOTAL 61, PASS 56, FAIL 0, SKIP 5. Archcheck: 512 files, 0 violations.
- `python3 tools/axiom0_parse_check.py --root build-snap-T599a`: AXIOM0-PARSE OK.
- `taskctl.py changes T599a`: exit 0. Harness: 1 pre-existing environment problem
  (`core.hooksPath=/dev/null` in this VM), unrelated.
- Not checked on Linux: windows-only intrinsic legs (41 skipped) — CI Windows leg decides.

## Files changed
- compiler/types/types.ax
- compiler/types/mod.ax
- compiler/types/check/items.ax
- compiler/types/check/calls.ax
- compiler/mir/builder.ax
- compiler/mir/lower/calls.ax
- compiler/mir/lower/control.ax
- compiler/mir/lower/places.ax
- compiler/mir/lower/rvalues.ax
- tests/run/enum_many_variants/big300.ax
- tests/run/enum_many_variants/big2100.ax
- tests/run/enum_many_variants/payload.ax

STATUS: COMPLETE round=1
