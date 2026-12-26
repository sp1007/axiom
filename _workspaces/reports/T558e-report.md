# T558e — E14.2 — Derived bodies call the trait method, not an inherent method of the same name

## Summary
Implemented trait-directed method lookup for generated `@derive` bodies and overloaded binary operators so that an inherent method with the same name as a trait method (`eq`, `cmp`, `hash`, `clone`, `add`, etc.) neither replaces the trait method nor causes `AX_TRAIT_AMBIGUOUS_METHOD`:

1. **`compiler/types/check/derive_ops.ax`**:
   - Added `dx_trait_name`, `dx_sv_from_str`, `dx_find_trait_method_impl`, and `pub fn tc_find_trait_method_by_name` to locate a method inside an `impl <Trait> for <T>` block directly, ignoring inherent methods of the same name.
   - Updated `dx_find_method` to resolve `PartialEq`, `Ord`, `Hash`, and `Clone` through their trait impl (matching `cx.current_impl.trait_path` by resolved trait item when available, then falling back to trait short name, and delegating to `find_method_in_scope` only for `TY_PARAM` bounds).
   - Updated `dx_method_op` and `dx_clone_value` to pre-bind the resolved trait method `HirItem` in `cx.thir.expr_methods` keyed by the generated `HIR_EXPR_METHOD_CALL` node.
   - Updated `dx_expand_clone` and `tc_expand_derive_op` to pass the derive operation `kind` (`DX_CLONE`, `DX_EQ`, `DX_CMP`, `DX_HASH`) into `dx_find_method` so `Copy` structs with both inherent `clone` and `impl Clone` still dispatch to `Clone.clone`.
2. **`compiler/types/check/calls.ax`**:
   - In `check_expr_method_call`, checked `cx.thir.expr_methods` for a pre-bound `HirItem` at `expr as usize` before falling back to `find_method_in_scope`. Ordinary method calls are untouched and remain `AX_TRAIT_AMBIGUOUS_METHOD` when both candidates exist.
3. **`compiler/types/check/coercion.ax`**:
   - Added `binop_trait_name` mapping binary operator indices (`16..27`) to `Add`, `Sub`, `Mul`, `Div`, `Rem`, `BitAnd`, `BitOr`, `BitXor`, `Shl`, `Shr`, `PartialEq`, and `Ord`.
   - In `check_binary`, queried `tc_find_trait_method_by_name` first so overloaded operators (`==`, `!=`, `<`, `<=`, `>`, `>=`, `+`, etc.) select the trait method directly when present, falling back to `find_method_in_scope` otherwise.

## Verification
All compiler builds and tests ran in `build-snap-T558e/`:
- Stage-3 build (`build_locked.py -- python tools/build_axiomc.py --stage 3 --out build --cache-dir _workspaces/artifacts/compiler-cache`):
  - `FIXED-POINT (O1) OK`: `sha256(axiomc2_O1) == sha256(axiomc3_O1) == f9b6f058063b38e3ad1750ff4913fc1f228f59a3fb8f00aa638687fa6cf8bc53` (11347456 bytes)
  - `STAGE0-GUARD OK`: axiomc1 and B produced byte-identical `.exe` on 7 smoke programs
  - Note: reduced stage-1 bundle hit stub `#00573` and automatically rebuilt stage 1 from the complete bundle.
- Targeted `axtest.py`:
  - `run/derive_bodies ui/derive selfhost/types`: 111/111 PASS (initial combined run with new tests was 113/116 PASS; the 3 failures were a test expectation typo `202`/`207` instead of `102`/`107` in `derive_and_ops.ax`, fixed and re-run below).
  - `run/derive_trait_method ui/derive_trait_method` (interp, native, native-O1): `TOTAL 5 PASS 5 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`.
  - `--smoke`: `TOTAL 59 PASS 59 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`.
- `python tools/archcheck.py`: `293 files scanned, 0 violations`.
- `taskgate.py` not run in impl phase (per `AGENTS.md`).

## Tests added
- `tests/run/derive_trait_method/derive_and_ops.ax`: verifies derived `Clone`, `PartialEq`, `Eq`, `Ord`, `Hash` and operators `==`, `!=`, `<`, `>=`, `+` on a member type `M`, a generic member type `G<M>`, and a generic wrapper `WP<T>` instantiated with `M` and `G<M>` all call the trait impls (never the inherent methods).
- `tests/ui/derive_trait_method/ambiguous_call_err.ax`: verifies an ordinary call `a.eq(view(b))` with both candidates still produces `AX_TRAIT_AMBIGUOUS_METHOD`.
- `tests/ui/derive_trait_method/inherent_only_err.ax`: verifies a member with only an inherent `eq` and no `impl PartialEq` produces `AX_DERIVE_FIELD_BOUND`.

## Files changed
- compiler/types/check/calls.ax
- compiler/types/check/coercion.ax
- compiler/types/check/derive_ops.ax
- tests/run/derive_trait_method/derive_and_ops.ax
- tests/ui/derive_trait_method/ambiguous_call_err.ax
- tests/ui/derive_trait_method/inherent_only_err.ax

STATUS: COMPLETE round=0
