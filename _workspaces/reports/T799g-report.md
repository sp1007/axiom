# T799g report — method calls do not walk all impls

The cost of a method call no longer depends on the number of `impl`s. Type checking of the 4x `scale` program (800 units, 1600 impls): 12.8 s
before, 0.88 s after, and it now grows linearly.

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
- `check_intrinsic_hir` (items.ax) looks for the `@intrinsic` attribute first (`tc_fn_is_intrinsic_decl`) and searches the impls for the original
  member only then. Before, it searched for every function and dropped the result when the attribute was missing; both tests only read. This was
  the rest of the quadratic cost (66 % of typeck at 1600 impls). It is the smallest item of T799f, done here because the limit of 1.4 needs it.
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

## Two failures of the full build, explained
Both came from axiom0 (stage 1), which is stricter than axiomc. axiomc accepts the code in both cases.
1. `memo.len < memo.cap` is read as a type argument list: now `memo.cap > memo.len`.
2. `AX_MOVE_USE_AFTER_MOVE` in `impl_index_is_current`. In a loop over a pointer local without a type annotation, axiom0 takes `let k = (*next).kind`
   for a type that moves, so `k == A || k == B` is an error. Reproduced with a 20-line program; annotated pointers are accepted. Not a memory failure.

## Evidence
"old" = the cached compiler of HEAD 998051fc, "new" = `build-snap-T799g/build/axiomc2.exe` (sha256 5a237b2fe30fbd11).
Logs: `_workspaces/artifacts/T799g-{fullbuild,speed,gate,memgate}.log`.
- Full build: `STAGE1 OK` (reduced bundle), `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`.
- Byte identity of the compiled bundle, old against new compiler: `-O1` 5a237b2fe30fbd11 both (stage A made by the HEAD seed = stage B made by A);
  `-O0` b8f3e2904540797e both.
- `compile_speed --workload scale --runs 3`, alternating old and new, build lock held. typeck 1x/2x/4x: old 0.832 / 4.321 / 12.793 s, new 0.241 / 0.519 /
  0.882 s: 4x is 14.5 times faster. Exponent 2x to 4x: old 1.57, new 0.77; 1x to 4x: old 1.97, new 0.94 (from these times). Limit 1.4: met.
  The machine was shared, so single exponents carry noise. Total CPU at 4x: 20.7 to 8.3 s.
- `typeck_scaling`: new compiler paths 4.54 (limit 12), impls 5.42 (limit 8), OK. Old compiler: impls 20.13, FAIL. The compiler from before T799e and T799g fails
  both shapes (55.95 and 23.77, measured earlier).
- `check` with the old and the new compiler on 2578 files (all of `tests/ui`, `tests/run`, `tests/perf/typeck_scaling`; no generated bundles, no files
  above 400 kB): exit code, stdout and stderr equal on every file.
- Before the last two edits (`check_intrinsic_hir`, pointer annotations): a debug build that did every lookup the old and the new way and crashes on a
  difference gave the same `check` output as the old compiler on 4237 files. Not repeated; neither edit touches a lookup result.
- Tests `impl_choice_*`, `impl_ambiguous_*`, `same_name_*` pass with the compiler before the change (12 of 12) and after it (task gate).
- `taskgate.py --task T799g --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2`: exit 0, `TOTAL 589 PASS 584 FAIL 0 SKIP 5`,
  BASELINE OK, archcheck 0 violations, 0 WEAK-NATIVE in own tests; 19 selfhost ids deferred to the periodic full run by the gate's own rule.
- `memgate.py --corpus full`: `MEMGATE PASS (8 workloads)`; self-build 947 MB (cap 1024), +4.1 % against the baseline.

## Still open
- T799f: its `check_intrinsic_hir` part is done. It can use `impl_index_fn_owner`, `impl_index_member_owner` and `trait_memo_find` from solver.ax.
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

STATUS: COMPLETE round=0
