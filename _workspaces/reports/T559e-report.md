# T559e — E14.2 — Derived `Debug`, `Default`, `Serialize`, `Deserialize` call the member through the trait

## Done in `paths:`

1. **Member calls select the trait by identity** (`compiler/types/check/derive_ops.ax`,
   `compiler/types/check/calls.ax`): new `tc_derive_member_method` — when the call being checked is
   inside a generated derive impl (`hir_derive_is_generated_impl`) of `Debug` / `Default` /
   `Serialize` / `Deserialize` and the method name is that trait's method (`debug_fmt` / `default` /
   `serialize` / `deserialize`), the method is resolved with `dx_find_trait_method_impl` against the
   trait item the generated impl's trait path resolves to (identity, not name: two traits named
   `Default` are distinguished), ignoring inherent methods. `check_expr_method_call` tries it before
   ordinary `find_method_in_scope`. Ordinary calls are untouched and stay
   `AX_TRAIT_AMBIGUOUS_METHOD`; a type-parameter member falls back to bound lookup, which already
   selects the trait method. `Deserialize` member reads go through the std generic helpers
   (`read_value<T: Deserialize>`, `default_value<T: Default>`), whose bound lookup already selects
   the trait method — verified by the run test (inherent `deserialize`/`default` not called).
2. **Headline no longer lies** (`compiler/diag/code.ax`, `compiler/types/check/items.ax`): the
   default message of `AX_DERIVE_UNSUPPORTED_ITEM` (305) is now "`@derive` is not supported for
   this item"; the Copy + Drop report keeps its exact headline as a literal. The union / empty-enum
   label already says the real reason.
3. **Tests**: `tests/run/derive_trait_method/derive_std_traits.ax` (member `M` with inherent
   `default`/`debug_fmt`/`serialize`/`deserialize` returning other results; field, default-variant
   payload and generic member; absent-field default), `tests/ui/derive_trait_method/`
   `ambiguous_std_call_err.ax` (direct call still ambiguous), `unsupported_union.{ax,test}`,
   `unsupported_empty_enum.{ax,test}`, `copy_with_drop_headline.{ax,test}` (headline unchanged),
   `user_default_deserialize_err.{ax,test}`.

## Verification (snapshot `build-snap-T559e`, Linux, `-j 2`)

- Round 0: `FIXED-POINT (O1) OK` sha256 `3ea6f316…`, targeted 70/71 (blocker below).
- Round 1 (architect opened `compiler/types/derive_check.ax`): both remaining items fixed there —
  `dc_adt_satisfies_trait` requires the generated impl's trait identity to match `cx.trait_sym_v`
  when resolved, so a user `Default` hiding std no longer satisfies the std check and
  `AX_DERIVE_FIELD_BOUND` is reported at the field; `dc_report_headline_label` gives union /
  empty-enum their own headlines, pins updated. `FIXED-POINT (O1) OK`
  sha256 `c9a1543b67548a605b07c52754ad824db063732010bdf12dc842910c579271dd`, peak ~867 MB.
- Targeted `axtest.py derive_trait_method derive_std`: TOTAL 71, PASS 71, FAIL 0, WEAK-NATIVE 0.
  Existing `tests/run/derive_std` output unchanged.
- `--smoke`: TOTAL 61, PASS 56, FAIL 0, SKIP 5. `tools/archcheck.py`: 511 files, 0 violations.

## Files changed
- compiler/diag/code.ax
- compiler/types/check/calls.ax
- compiler/types/check/derive_ops.ax
- compiler/types/check/items.ax
- compiler/types/derive_check.ax
- tests/run/derive_trait_method/derive_std_traits.ax
- tests/ui/derive_trait_method/ambiguous_std_call_err.ax
- tests/ui/derive_trait_method/copy_with_drop_headline.ax
- tests/ui/derive_trait_method/copy_with_drop_headline.test
- tests/ui/derive_trait_method/unsupported_empty_enum.ax
- tests/ui/derive_trait_method/unsupported_empty_enum.test
- tests/ui/derive_trait_method/unsupported_union.ax
- tests/ui/derive_trait_method/unsupported_union.test
- tests/ui/derive_trait_method/user_default_deserialize_err.ax
- tests/ui/derive_trait_method/user_default_deserialize_err.test

STATUS: COMPLETE round=1
