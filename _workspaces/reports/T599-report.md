# T599 — E14.6: A value of an associated type has its own type

## Summary

Associated type projections (`Self.Item`, `T.Item`, `Future.Output`, `Iterator.Item`, generic trait projections, supertrait projections) now have their own distinct `TypeKind` (`TY_ASSOC = 61u8`) in `compiler/types/types.ax` instead of aliasing `TY_PARAM(0)` or `TC_ASSOC_PARAM_BASE + n`.

### Key changes

1. **Dedicated `TY_ASSOC` representation (`compiler/types/types.ax`, `compiler/types/layout.ax`, `compiler/types/typeck.ax`)**:
   - Added `TY_ASSOC = 61u8`, `AxType.assoc_trait: *const HirItem` (kept separate from `AxType.def` so trait-object/erasure checks inspecting `def->kind == HIR_ITEM_TRAIT` never misclassify a projection), and `intern_assoc_ty(ti, base, trait_def, name, args, arg_count)`.
   - `TY_ASSOC` hashes and compares by `(pointee, assoc_trait, name, args...)`, never compares equal to `TY_PARAM`, unifies structurally in `type_vars_unify_compound`, and substitutes its base and trait arguments in `subst_type_with_vars` and `subst_ty_self`.
   - `type_is_copy` / `type_copy_facts`: `TY_ASSOC` is `Copy` only when listed in the active `TypeInterner.copy_assoc_args` (`where T.Item: Copy` / `where Self.Item: Copy`), never cached on `AxType.copy_state`, and never implied by `T: Copy`.
   - Removed the two ADR-0067 D6 / T558a limits:
     - Bare `TY_PARAM` is `Copy` when its `Copy` bound is in scope (`type_is_copy`, `tc_is_copy_here`, `satisfies_bound`, `drop_type_may_copy`).
     - Removed the `assoc` exception in `copy_req_env_scope` (`compiler/own/unsafe.ax`).

2. **Normalization and diagnostics (`compiler/traits/mono.ax`, `compiler/traits/solver.ax`, `compiler/types/check/calls.ax`, `compiler/types/check/items.ax`, `compiler/types/check/coercion.ax`, `compiler/types/check/exprs.ax`)**:
   - Added `mono_type_has_assoc` and `mono_normalize_assoc_ty` in `compiler/traits/mono.ax`, and `tc_normalize_assoc_ty` in `compiler/types/check/calls.ax`.
   - Concrete bases (`S`, `W<i32>`, coroutines, impl's own `Self`) and bound equalities (`Src<Item = i32>`, `Future<Output = T>`) normalize immediately in typeck (including free generic call return types in `check_call_rest` and `T.Item` paths in `tc_param_assoc_projection`). Parameter bases stay `TY_ASSOC` until monomorphization (`mb_resolve_ty`, `mb_instantiate_default`, `mb_mono_find_or_create`), normalizing before layout, drop glue, and MIR verification.
   - `type_error_mismatch` (`compiler/types/typeck.ax`) formats `TY_ASSOC` as `T.Item` (or `Self.Item`) in `AX_TYPE_MISMATCH` and appends `; consider changing the return type to \`-> T.Item\`` on return-type mismatches.
   - `tc_record_copy_assoc_scope` (`compiler/types/check/items.ax`) records `where T.Item: Copy` projections in `Thir.copy_assoc_scopes` and activates `copy_assoc_args` during body typechecking, and `own_set_copy_assoc_scope` activates them in `compiler/own/move.ax`, `compiler/own/init.ax`, and `compiler/own/unsafe.ax`.

3. **MIR & Interpreter (`compiler/mir/builder.ax`, `compiler/mir/drop.ax`, `compiler/mir/async_lower.ax`, `compiler/mir/lower/control.ax`, `compiler/mir/lower/mono.ax`, `compiler/interp/exec/stmt.ax`)**:
   - Trait method calls substitute `Self` and trait generic arguments into `callee_op.constant.ty` and normalize `TY_ASSOC` (aligning normalized bound return/argument types for MIR call verification).
   - `al_types_structurally_eq` handles `TY_ASSOC`.
   - `interp_caplock_on_ref` (`compiler/interp/exec/stmt.ax`) exempts `TY_COROUTINE` pointees alongside `(*body).async_lowered` now that `Future.poll` carries its real `mut_view<TY_COROUTINE>` receiver type rather than unsubstituted `mut_view<Self>`.

### Round 1 QA Fixes (`_workspaces/reports/T599-qa.md`)

- **F1 (`where T.Item: Copy` call-site enforcement)**: In `compiler/own/unsafe.ax` (`copy_req_lower`), read the full dotted path text via `source_db_span_text` using `(*c.thir).interner.source_db` (falling back to `(*c.thir).source_db` and `(*ht).path.name.v`), and search both `(*gp).bounds` and `where` predicates (`ps.wc` / `ps.own_wc`) for the trait declaring the associated type. Verified `where_assoc_copy_call_err.ax` (covering both `T: Src` + `where T.Item: Copy` with/without copy in body and split `where T: Src, T.Item: Copy`) fails with `AX_TRAIT_UNSATISFIED_BOUND` consistently across `check`, `run`, and `build`.
- **F2 (`where T.Item: Copy` visibility inside generic bodies)**: Activated `(*cx.thir).interner.copy_assoc_args` around `check_block` in `compiler/types/check/items.ax` (`check_item_body`), and updated `satisfies_bound_depth` (`compiler/traits/solver.ax`) to accept unnormalized `TY_ASSOC` (like `TY_PARAM`) so `compiler.own.unsafe` (`copy_req_check_use`) is the single authoritative checker of `Copy` bounds on generic projections (`where T.Item: Copy` passes `dup(s.get())` and forwarding in `where_assoc_copy_forward.ax`, while missing `T.Item: Copy` rejects `dup(s.get())` with `AX_TRAIT_UNSATISFIED_BOUND` in `item_no_copy_bound_call_err.ax`).

### Round 2 QA Fixes (`_workspaces/reports/T599-qa.md` F3 — `memgate`)

- **F3 (`memgate` arenas_bytes regression)**:
  - Removed `pub assoc_trait: *const HirItem` from `AxType` (`compiler/types/types.ax`), storing the `TY_ASSOC` trait pointer in the unused `captures` pointer slot via `ax_type_assoc_trait` / `ax_type_set_assoc_trait` (keeping `def` null so concrete trait-object/erasure checks remain unaffected).
  - Shared `AxType.param_index` for `TY_VAR`/`TY_INT_VAR`/`TY_FLOAT_VAR` (`var_id`), updating `compiler/types/types.ax`, `compiler/types/check/items.ax`, and `compiler/types/check/thir_emit.ax`, reducing `size_of<AxType>()` from 176 to 168 bytes.
  - Replaced temporary `TypeId` array arena allocations before `intern_type` (which already duplicates them) with stack buffers (`<= 16` elements) in `compiler/types/types.ax` (`subst_type_with_vars`, `subst_adt_with_vars`) and `compiler/types/check/items.ax` (`hir_type_to_typeid`, `collect_item_sig`, `tc_trait_own_param_args`).
  - Result: **`MEMGATE PASS (5 workload(s))`** on `--corpus small --milestone M2`: `b1_hello_O0` +1.5%, `b1_hello_O1` +1.5%, `b2_json_fmt_O1` -0.4%, `b3_intrinsic_ops_O1` +0.0%, `b4_gen_large_O1` +0.5%.

### Former param-index-for-associated-type sites removed

Every site in `compiler/types` and `compiler/traits` that previously gave an associated type a `TY_PARAM` index has been removed (verified via `git grep -n "TC_ASSOC_PARAM_BASE\|ap_idx\|fut_gslice" compiler/types compiler/traits` returning empty):

- `compiler/types/check/items.ax` (2 sites: trait associated type declaration and trait member signature lowering): previously interned `Self.Item` as `TY_PARAM(ap_idx = 0)` for non-generic traits or `TY_PARAM(TC_ASSOC_PARAM_BASE + n)` for generic traits; now interns `TY_ASSOC(<Self as Trait<args...>>.Item)`. `tc_replace_trait_assoc_params` was updated to match `TY_ASSOC` by associated type `name.v` rather than `TY_PARAM` indices.
- `compiler/types/check/calls.ax`: removed the `fut_gslice` workaround that passed `Future.Output` as type argument 0 to `poll`; `Future.poll` now uses standard `TY_ASSOC` substitution + normalization.
- `compiler/types/typeck.ax`: removed `TC_ASSOC_PARAM_BASE` constant.

### Notes on T599c (free-function / subtrait associated type spelling)

- No `std/` module or existing test failed due to T599c not yet being implemented.
- In `tests/run/assoc_projection/closure_default_super_generic.ax`, subtrait `Sub: Base` exercises supertrait `Self.Item` through default method calls (`let i = self.get(); self.put(i);`) rather than spelling `Self.Item` in `Sub`'s own method signature, as resolver inheritance of supertrait associated type names is tracked under T599c.

## Verification

- **Stage-3 bootstrap (`build-snap-T599/`, HEAD `1a1eaa6` + 47 files)**:
  - `FIXED-POINT (O1) OK`: `sha256(axiomc2_O1) == sha256(axiomc3_O1) == 6bdcfcfe6260b911217a564a152d2f20b369cf60ad6bc763255ab8558858e702` (7,301,632 bytes)
  - `STAGE0-GUARD OK`: `axiomc1` and `B` produced byte-identical `.exe` on 7 smoke programs
- **`memgate.py --corpus small --milestone M2`**:
  - `MEMGATE PASS (5 workload(s))` (`b1_hello_O0`: +1.5%, `b1_hello_O1`: +1.5%, `b2_json_fmt_O1`: -0.4%, `b3_intrinsic_ops_O1`: +0.0%, `b4_gen_large_O1`: +0.5%)
- **Targeted `axtest.py` (`run/assoc_projection`, `ui/assoc_projection`, `selfhost/types`, plus round-1 full targeted sweep)**:
  - `run/assoc_projection` + `ui/assoc_projection` + `selfhost/types`: `TOTAL 41 PASS 41 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`
  - Full targeted sweep (`run/assoc_projection`, `ui/assoc_projection`, `run/copy_generic`, `ui/copy_generic`, `run/async`, `std/iter`, `selfhost/types`, `selfhost/own_mir_verify`): `TOTAL 409 PASS 409 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`
- **`axtest.py --smoke`**:
  - `TOTAL 59 PASS 59 FAIL 0 SKIP 0 XFAIL 0`
- **All 13 probes in `_workspaces/parked/T558a-round2/probes/` + F1/F2 repros**:
  - `check`, `run`, and `build` agree on all probes and on `where_assoc_copy_call_err.ax` (`check=1`, `run=1`, `build=1`, `AX_TRAIT_UNSATISFIED_BOUND`) and `where_assoc_copy_forward.ax` (`run=0`, `build=0`, stdout `7 7\n9 9\n11 11\n`).
- **Static checks**:
  - `python tools/archcheck.py`: `293 files scanned, 0 violations`
  - `git grep -rn "xfail: T599" tests`: empty (all 5 former `xfail: T599` markers removed and passing)

## Files changed

- compiler/interp/exec/stmt.ax
- compiler/mir/async_lower.ax
- compiler/mir/builder.ax
- compiler/mir/drop.ax
- compiler/mir/lower/control.ax
- compiler/mir/lower/mono.ax
- compiler/own/init.ax
- compiler/own/move.ax
- compiler/own/unsafe.ax
- compiler/traits/mod.ax
- compiler/traits/mono.ax
- compiler/traits/solver.ax
- compiler/types/check/calls.ax
- compiler/types/check/coercion.ax
- compiler/types/check/exprs.ax
- compiler/types/check/items.ax
- compiler/types/check/thir_emit.ax
- compiler/types/layout.ax
- compiler/types/mod.ax
- compiler/types/typeck.ax
- compiler/types/types.ax
- tests/run/assoc_projection/big_item_size_align.ax
- tests/run/assoc_projection/closure_default_super_generic.ax
- tests/run/assoc_projection/copy_bound_assoc.ax
- tests/run/assoc_projection/drop_once.ax
- tests/run/assoc_projection/option_and_tuple.ax
- tests/run/assoc_projection/std_iter_and_future.ax
- tests/run/assoc_projection/two_params_different_items.ax
- tests/run/assoc_projection/where_assoc_copy_forward.ax
- tests/run/copy_generic/bare_param_copy.ax
- tests/ui/assoc_projection/head_item_concrete_double_drop_err.ax
- tests/ui/assoc_projection/head_item_wrapped_double_drop_err.ax
- tests/ui/assoc_projection/item_array_tuple_bound_err.ax
- tests/ui/assoc_projection/item_first_param_double_drop_err.ax
- tests/ui/assoc_projection/item_leak_first_param_err.ax
- tests/ui/assoc_projection/item_no_copy_bound_call_err.ax
- tests/ui/assoc_projection/item_no_copy_bound_err.ax
- tests/ui/assoc_projection/item_second_param_double_drop_err.ax
- tests/ui/assoc_projection/pull_give_type_mismatch_err.ax
- tests/ui/assoc_projection/where_assoc_copy_call_err.ax
- tests/ui/copy_generic/assoc_item_as_param_err.ax
- tests/ui/copy_generic/assoc_item_closure_err.ax
- tests/ui/copy_generic/assoc_item_closure_param_err.ax
- tests/ui/copy_generic/assoc_item_in_closure_err.ax
- tests/ui/copy_generic/assoc_item_nested_closure_err.ax
- tests/ui/copy_generic/assoc_item_wrapped_err.ax
- tests/ui/copy_generic/bare_union_twice_err.ax

STATUS: COMPLETE round=2
