# T558h report

## Summary
- Implemented generic impl bound checking at use sites (operators, method calls, trait default methods, and index expressions) so programs whose generic impl bounds are unsatisfied are rejected at typecheck with `AX_TRAIT_UNSATISFIED_BOUND` instead of failing later in the linker or interpreter (`spec/SPEC-61-reflection-derive.md`, `spec/diagnostics.md`).
- In `compiler/traits/solver.ax` (re-exported from `compiler/traits/mod.ax`):
  - Added `check_params: bool` to `satisfies_bound_depth` and `impl_bounds_satisfied` so `check_impl_use_bounds` checks `TY_PARAM` against enclosing `caller_fn` / `caller_impl` bounds (including supertraits via `param_satisfies_auto_trait` / `item_declares_param_bound`), while keeping existing `satisfies_bound` behavior unchanged.
  - Added `ImplBoundFailure`, `check_impl_use_bounds`, `find_trait_impl_for_target` (for default trait methods), and `hir_item_is_package_type`.
  - `find_unsatisfied_bound_root` recurses through matching generic impls to report the deepest unsatisfied type/trait/impl leaf (e.g. `N` for `W<W<N>>`), and defers direct or transitive `Copy`-root failures to T558a (`compiler/own/unsafe.ax`) so ownership-pass diagnostics are not duplicated or short-circuited.
- In `compiler/types/check/calls.ax` and `compiler/types/check/exprs.ax`:
  - Recorded enclosing `cx.current_fn` (`key | 1`) and `cx.current_impl` (`key | 3`) in `thir.expr_methods` alongside `expr -> method_item` for method calls, overloaded binary operators, and index operators.
- In `compiler/types/check/impl_bounds.ax` (called from `check_all_bounds` in `compiler/types/check/items.ax` after `finalize_types`):
  - Checks all recorded impl uses (skipping bodies of generated `@derive` impls already checked by `typeck_check_derives`).
  - Emits `AX_TRAIT_UNSATISFIED_BOUND` at the operator or call span, naming the type, the missing trait, and the impl requiring it, with help suggesting ``add `@derive(<Trait>)` to `<Type>` `` for derivable traits on package types, ``implement `<Trait>` for `<Type>` `` for non-derivable/user traits on package types, or ``consider restricting type parameter `<T>` with `<T>: <Trait>` `` for generic parameters.
- In `compiler/types/check/coercion.ax`:
  - Fixed `UNOP_DEREF` (`*x`) when `x` already has `TY_ERROR` to propagate the error type instead of emitting a second, misleading `AX_TYPE_UNSUPPORTED_IN_BOOTSTRAP` (T558b-report.md round 2).

## Files changed
- compiler/traits/mod.ax
- compiler/traits/solver.ax
- compiler/types/check/calls.ax
- compiler/types/check/coercion.ax
- compiler/types/check/exprs.ax
- compiler/types/check/impl_bounds.ax
- compiler/types/check/items.ax
- tests/run/impl_bounds/generic_fn_bound.ax
- tests/run/impl_bounds/satisfied_bounds.ax
- tests/ui/impl_bounds/deref_error_operand_err.ax
- tests/ui/impl_bounds/derive_eq_array_err.ax
- tests/ui/impl_bounds/derive_eq_method_err.ax
- tests/ui/impl_bounds/derive_eq_op_err.ax
- tests/ui/impl_bounds/derive_nested_err.ax
- tests/ui/impl_bounds/generic_fn_missing_bound_err.ax
- tests/ui/impl_bounds/manual_where_impl_err.ax
- tests/ui/impl_bounds/std_traits_err.ax

## Tests
All builds and test runs executed in isolated snapshot `build-snap-T558h` (HEAD `cd4e315` + T558h changes):
- `python tools/axiom0_parse_check.py --root build-snap-T558h`: `AXIOM0-PARSE OK`
- `python tools/build_axiomc.py --stage 3` (via `build_locked.py`): `FIXED-POINT (O1) OK`, `sha256(axiomc2_O1) == sha256(axiomc3_O1) == 04a75a7f4bc18f5abde49650d6b56b86e1c4efa5747d6b69c3042717e25a27f3` (8498176 bytes), `STAGE0-GUARD OK`
- `axtest.py --compiler build/axiomc2.exe --no-cache --filter impl_bounds --verbose`: `TOTAL 14 PASS 14 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0` (covers interp, native, native-O1 with exact stdout for `tests/run/impl_bounds`, and all 8 `tests/ui/impl_bounds` cases)
- `axtest.py --compiler build/axiomc2.exe --no-cache --filter ui/copy_generic`: `TOTAL 72 PASS 72 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`
- `axtest.py --compiler build/axiomc2.exe --filter ui/derive --filter run/derive_bodies --filter ui/traits --filter run/traits --filter ui/assoc_projection --filter ui/generics`: `TOTAL 123 PASS 123 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`
- `axtest.py --compiler build/axiomc2.exe --smoke`: `TOTAL 61 PASS 61 FAIL 0 SKIP 0 XFAIL 0`
- `python tools/archcheck.py`: 0 violations
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T558h`: clean (17 files + report)
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: 0 problems for T558h (2 pre-existing unrelated problems in `T559y`/`T559z` outside T558h paths)
- No existing test was modified or newly rejected; full `taskgate.py` is deferred to the `qa` stage per AGENTS.md.

## Spec deviations
none

## Follow-ups
none

STATUS: COMPLETE round=0
