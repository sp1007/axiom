# T799g report — method calls do not walk all impls

STATE (2026-12-25): code complete in the main tree, NOT accepted yet. Full build waiting for the build lock (`fullbuild.log` in the scratch directory).
The first full build failed: axiom0 reads `memo.len < memo.cap` as a type argument list; now written `memo.cap > memo.len`.
Left to do, in this order:
1. in build-snap-T799g: `python tools/build_axiomc.py --out build --time-passes` (lock, 4 GB): needs FIXED-POINT (O1) OK, STAGE0-GUARD OK
2. compile one bundle (old.ax) with old.exe and with the new compiler at -O0 and -O1: same bytes
3. `cmp_all3.log`: dbg3.exe against old.exe, `check` on tests, examples, std: 0 differ
4. `python tools/taskgate.py --task T799g --compiler build/axiomc2.exe -j 2`; `python tools/memgate.py --corpus full`

## Change
- `compiler/traits/solver.ax`: `ImplIndex`. The impls are grouped by the head of their registered self type (definition of a struct or enum,
  number of tuple fields, else the `TypeId`). `find_method_in_scope` and `find_generic_trait_of_method_impls` read the bucket of the receiver, the
  bucket of its pointee (a `view` receiver) and the impls without a registered type, merged in item order. A bucket is a superset: the old
  test (`receiver_matches_impl_self`) and the old counting, ambiguity and default-instance rules run on every candidate, unchanged.
- Blanket impls (`impl<T> Tr for T`) need no list of their own: `receiver_matches_impl_self` accepts them only for a receiver with the same `TypeId`
  (a type parameter). They have the `TypeId` bucket. Existing behaviour, kept: such an impl gives no method to a concrete receiver.
- Traits are candidates only for a generic receiver or a coroutine, as before; the method name is tested before the bounds.
- `pre_find_method_types` (patterns.ax) resolves every self type when the index is built. After that it resolves again, for every call and in
  item order, only the impls whose resolution left something behind (a diagnostic, inference variables, pending literal checks).
- `tc_method_impl_matches_receiver` (items.ax) and the new `tc_fn_owner` (calls.ax, around `tc_fn_enclosing_impl`) take the owner of a method from the
  index: the first impl in item order, by node or by function symbol. No entry means the old walk, never "no match".
- `TraitMemo` (solver.ax): `find_trait_item` walks all items for every `impl Trait for`. One pass asks once per different trait path. Used by the index,
  `check_impl_supertraits`, `check_send_share_impl_safety`, `tc_instantiate_default_methods` (items.ax), `mono_seed_hir_items` (mono.ax).
- `traits_check_overlap` compares the same pairs in the same order, from an array of the trait impls instead of the item list.

## Why the index cannot be stale
It is found by the address of the `HirFile` in `thir.expr_methods` (scheme of `mb_item_cache`), so a new THIR has none. Every reader asks
`impl_index_is_current`; if that fails, or there is no index, it walks all items as before.
- Derived impls are made in `compiler/syntax/derive.ax`, before HIR; renamed `drop` members and default-method instances in `typeck_into` before pass 1a.
  No lookup runs before that. Bodies of derived methods (`derive_ops.ax`) add statements, not items.
- During body checking only closures are added: functions at the end of the list. `is_current` follows the tail; an impl or trait there, or another
  list head, makes the index stale. Instances of generic functions, multiversion clones and async `impl Future` items come after type checking.
- The self type of an impl changes once, from "not registered" to its type (pass 1b). An impl without a type is a candidate for every
  receiver, so an early index is slow, not wrong; `impl_index_refresh` builds it again when types have arrived.
- Aliases and associated types: the bucket uses the registered (resolved) type, not the text. Imports and visibility play no part in this lookup, before or after.
- Primitives, arrays, slices, closures, functions, `dyn`: matched by equal `TypeId` only, which is the bucket. Auto-deref happens in the callers.
- `TraitMemo` compares the whole input of `find_trait_item`: symbol, written name, and the definition recorded by name resolution (domain, module, own
  name; scope and imports are decided there). It lives in one pass, or in the index and under its check.

## Evidence
Scratch directory: C:/Users/sp/AppData/Local/Temp/claude/s/392722426017/scratchpad/T799g. old.exe = HEAD 998051fc, new3.exe = this change, both compiled by the same compiler.
- `compile_speed --workload scale --runs 2`, busy machine, not measured at the same time. typeck old.exe: 0.883 / 4.370 / 19.980 s (1x/2x/4x); new3.exe: 0.383 /
  0.724 / 2.093 s. 4x is 9.5 times faster. Exponent 2x to 4x: 2.19 before, 1.53 after. The limit of 1.4 is NOT met.
- `typeck_scaling`: new3.exe paths 4.90 (limit 12), impls 3.64 (limit 8). Compiler before T799e and T799g: 55.95 and 23.77, both FAIL.
- Tests `impl_choice_*`, `impl_ambiguous_*`, `same_name_*` pass with the compiler before the change (12 of 12).
- Debug build of version 1 (each lookup done the old and the new way, crash on a difference): tests/ui + tests/verify, 873 files, 0 differ. Version 3: running.
- archcheck: 0 violations.

## Still open
- Exponent: `find_orig_impl_member_with_thir`, called by `check_intrinsic_hir` (items.ax) for every function, is what remains: 66 % of typeck at 1600 units,
  nothing else is above 5 %. It is cause 3 of the T799 profile and belongs to T799f. T799f can use `impl_index_fn_owner`, `impl_index_member_owner` and
  `trait_memo_find` from solver.ax.
- `check_expr_method_call` walks the items for a `const`/`static` of the same name when the receiver is a type name (`S.new()`). Not measured, not changed.
- An operator or index expression on a user type builds no index; it uses the one of an earlier method call, else it walks (coercion.ax, exprs.ax).

## Files changed
- compiler/traits/mono.ax
- compiler/traits/solver.ax
- compiler/types/check/calls.ax
- compiler/types/check/items.ax
- compiler/types/check/patterns.ax
- tests/perf/typeck_growth/typeck_growth.py
- tests/perf/typeck_growth/typeck_growth.test
- tests/perf/typeck_scaling/impl_ambiguous_blanket_first_ui.ax
- tests/perf/typeck_scaling/impl_ambiguous_specific_first_ui.ax
- tests/perf/typeck_scaling/impl_choice_blanket_first_run.ax
- tests/perf/typeck_scaling/impl_choice_specific_first_run.ax
- tests/perf/typeck_scaling/same_name_run/axiom.toml
- tests/perf/typeck_scaling/same_name_run/src/a.ax
- tests/perf/typeck_scaling/same_name_run/src/b.ax
- tests/perf/typeck_scaling/same_name_run/src/main.ax
- tests/perf/typeck_scaling/same_name_ui/axiom.toml
- tests/perf/typeck_scaling/same_name_ui/src/a.ax
- tests/perf/typeck_scaling/same_name_ui/src/b.ax
- tests/perf/typeck_scaling/same_name_ui/src/main.ax
- tests/perf/typeck_scaling/typeck_scaling.py
- tests/perf/typeck_scaling/typeck_scaling.test

STATUS: BLOCKED work in progress
