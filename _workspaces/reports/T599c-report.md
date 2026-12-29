# T599c — E14.6: `S.Item` in free generic function signatures and bodies

## Summary

`S.Item` already lowered through T599's projection for the plain signature case; the remaining gaps were
supertrait `Self.Item`, ambiguity, and projection types not being normalized once inference solved the
variable inside them.

### Changes

1. **Resolver supertraits (`compiler/resolve/resolver.ax`)**: new `find_member_in_trait` walks a trait and
   its supertraits (depth-capped), so `Self.Item` inside `trait Sub: Base` resolves to `Base`'s associated
   type. Used for trait heads, impl heads, and struct heads.
2. **Supertrait associated type in default-method instances (`compiler/types/check/items.ax`)**:
   `tc_resolve_impl_assoc_ty` falls back to substituting the concrete `Self` and mono-normalizing when the
   impl's own trait does not declare the associated type (it comes from a supertrait impl);
   `tc_lower_self_assoc_path` mono-normalizes with a concrete `Self`; the active-scope symbol route in
   `lookup_path_type` applies the same resolution.
3. **Ambiguity diagnostic (`compiler/types/check/items.ax`)**: `tc_ambiguous_assoc_traits` collects distinct
   traits declaring the associated type among a parameter's bounds and `where` predicates (through
   supertraits); two or more emit `AX_TRAIT_AMBIGUOUS_METHOD` at the path naming both traits, with help
   `bind it in one bound, for example \`T: Trait<Item = ...>\`, or drop one of the bounds`. A binding in one
   bound still resolves through `tc_param_assoc_projection`, so the suggested spelling works.
4. **Projection normalization at call sites (`compiler/types/check/calls.ax`)**: each argument's expected
   type is normalized before checking it (an earlier argument may have solved the variable inside
   `Option<I.Item>`), and the callee expression type is re-recorded normalized after arguments are checked,
   so MIR verification compares the destination with `T.Item`, not `?T.Item`. This fixes nested forwarding
   `fn nested<S: Src>(s: view<S>) -> S.Item { pull(s) }` and passing `Option.Some(9)` to `Option<I.Item>`.

No new syntax. Pointer bindings annotated; no `field < expr` added in compiler/std.

## Tests

- `tests/run/assoc_signature/` (interp/native/native-O1, exact stdout, WEAK-NATIVE 0):
  `pull_basic` (signature, nested call, subtrait default `Self.Item`), `option_item`
  (`Option<I.Item>` parameter, body annotation), `droppable_item` (dropped once through nested `-> T.Item`),
  `where_copy_twice` (`where I.Item: Copy` used twice).
- `tests/ui/assoc_signature/`: `unknown_assoc_err` (`AX_NAME_UNRESOLVED`),
  `ambiguous_assoc_err` (`AX_TRAIT_AMBIGUOUS_METHOD`), `wrong_result_type_err` (`AX_TYPE_MISMATCH`),
  `twice_no_copy_err` (`AX_MOVE_USE_AFTER_MOVE`).

## Verification (snapshot `build-snap-T599c`, HEAD `a392ac21` + change set)

- `build_axiomc.py --stage 3`: `FIXED-POINT (O1) OK`
  sha256 `dc0e21a15b64149e8d42beb1014cb91d4134113ed349385ff43c015b184eb521` (8,074,784 bytes).
- Targeted `run/assoc_signature ui/assoc_signature` (`--no-cache`, `-j 2`): TOTAL 16 PASS 16 FAIL 0,
  WEAK-NATIVE 0.
- Affected `run/assoc_signature ui/assoc_signature run/assoc_projection ui/assoc_projection run/trait2
  run/trait_default_own`: TOTAL 83 PASS 83 FAIL 0.
- Wider `run/generic ui/generic run/trait run/copy_generic ui/copy_generic selfhost/types run/for`:
  TOTAL 276 PASS 266 FAIL 4 SKIP 6. The 4 failures are `ui/copy_generic/qa_item_*_err.ax`, pre-existing at
  HEAD: the HEAD seed compiler reports the same `AX_MOVE_OUT_OF_PLACE` (array-element move, T593) instead of
  the annotated `AX_MOVE_USE_AFTER_MOVE`; not caused by this change set and outside its paths.
- Smoke: TOTAL 61 PASS 56 FAIL 0 SKIP 5. `archcheck`: 511 files, 0 violations. Harness: OK.

## Files changed

- compiler/resolve/resolver.ax
- compiler/types/check/calls.ax
- compiler/types/check/items.ax
- tests/run/assoc_signature/droppable_item.ax
- tests/run/assoc_signature/option_item.ax
- tests/run/assoc_signature/pull_basic.ax
- tests/run/assoc_signature/where_copy_twice.ax
- tests/ui/assoc_signature/ambiguous_assoc_err.ax
- tests/ui/assoc_signature/twice_no_copy_err.ax
- tests/ui/assoc_signature/unknown_assoc_err.ax
- tests/ui/assoc_signature/wrong_result_type_err.ax
- _workspaces/reports/T599c-report.md

STATUS: COMPLETE round=0
