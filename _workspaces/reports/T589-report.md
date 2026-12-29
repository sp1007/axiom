# T589 report — E14.6 reject moves out of a `view` (impl rounds 0-1)

## Summary

Implemented ADR-0067 D2 rule 1: every by-value use of an owner-like place whose
path goes through a `Deref` of a `view` is rejected with
`AX_MOVE_OUT_OF_PLACE` (351, reused), one error per move, with help naming the
exact replacement (`view(place)`, `place.clone()`, and for a type parameter
also a `<T>: Copy` bound). All goal forms are covered: `let a = *p`,
`let a = p.r` twice, `eat(p.r)` in a loop, `let a = p[0]`, pattern payload
use at the use site (`eat(q)`, `return q`, nested `eat(z)`), generic
`dup<T>(p: view<T>) -> T`, method `self.r` with `self: view<Self>`, stored
view `h.v.r`, tuple `*t.0`, local `let v = view(r); let a = *v` (reported as
`cannot move \`r\` out of a \`view\``, help `view(r)` / `r.clone()`), aggregate
return `(p.r, p.n)`, closure capture `|| eat(p.r)`, and duplicating a struct
that stores `mut_view<i32>` (`*p`, `h.inner`, `p.m`). Read-only
`match p.r` bindings (REQ-OWNER-013), guard matches, `T: Copy`,
`clone()`, `match view(p.r)`, `_`, Copy fields and method calls stay valid
and drop each `R` once (`tests/run/move_out_view/valid.ax`, exact stdout on
interp/native/native-O1, 0 WEAK-NATIVE).

## Design

All in `compiler/own/init.ax`:

- One owner-like predicate `own_owner_facts` / `own_type_owner_like` for
  T590/T593 reuse: non-Copy and, by value transitively, a destructor
  (`mir_type_needs_drop`), `mut_view`, closure, coroutine, owned `dyn`
  (a struct with a destructor), or a type parameter without a `Copy` bound
  in scope. It returns `hard` (scope-independent) plus a bitmask of stored
  type parameters, so the generic-body check and the per-instance check
  (T558a) share one walk. Linear on nested types via spare bits of
  `AxType.copy_state` (64 = owner-like/active, 128 = known; 64 alone while
  the walk is active makes a by-value cycle answer hard and uncacheable)
  with the parameter mask in `copy_params` only when it is stable;
  closure/coroutine/associated types and unstable Copy facts are
  uncacheable. Array length 0 is not owner-like; plain non-Copy structs
  without a destructor are not owner-like yet (T594).
- Through-view detection walks projections with prefix types: a `view`
  deref (including downcast on a view, and index into slice/`str`) marks
  the path; a raw-pointer deref resets it (raw paths unchanged, a later
  view deref counts again); `mut_view` deref keeps the previous state
  (T590 owns those places). Hidden in-place pattern bindings recurse into
  the holder source place, so `eat(q)` through a view errors at the use
  while `eat(g)` through `mut_view` stays valid.
- Hooks in the exact visitor (`own_do_move`) and in the 1-bit fast path
  (`own_bits_do_move`, `own_bits_use_and_move`) — without the fast-path
  hook the check never fires. `own_pat_payload_moved` and
  `own_operand_leaves_view` now use owner-like instead of `needs_drop`.
- Two suppressions keep older, more specific diagnostics: the scrutinee
  holder copy (`_2 = copy (*p).0`, only discriminant/downcast-inspected
  and dropped) and a call's function operand (lent-closure
  `AX_MOVE_USE_AFTER_MOVE`). Suppression only silences rule-1 reporting;
  state marking still runs (a `?` closure capture still errors on second
  call). Indexed scrutinee copies are not exempt, so array-element
  pattern moves keep their `AX_MOVE_OUT_OF_PLACE`.
- Place formatting for diagnostics: trailing derefs become leading stars
  (`*p`, `*t.0`), automatic derefs are unwritten (`p.r`, `p[0]`, `h.v.r`,
  `self.r`), starred places parenthesize in help (`(*p).clone()`), and an
  unnamed local view root is resolved back through copies to the `view(r)`
  source local. Pattern-payload help now reads: bind without `mut` and
  only read it, read it through `view(q)`, or copy it with `q.clone()`.

No compiler file outside `paths:` breaks the rule: stage-2 B compiled the
whole compiler+std bundle with the new check and reported no violations,
so no architect unblock was needed for compiler bodies. Every new pointer
binding is annotated (CI #318 lesson).

## std fixes

Only tuple impls moved elements out of views; both are inside `paths:`:

- `std/core/cmp.ax`: `PartialEq`/`Ord` for tuples of arity 2/3/4
  destructured `let (a, b) = *self;`. Rewritten to read in place
  (`self.0 == other.0 && ...`, `compare_item(view(self.0), view(other.0))`).
- `std/core/hash.ax`: `Hash` for tuples of arity 2/3/4, same destructure.
  Rewritten to `hash_item(view(self.0), mut_view(*state))` per element.

`(1, d) == (1, e)` with droppable elements, cmp, hash and derived
`W<T>` with `T = (i32, D)` now drop each element exactly once
(`tests/run/move_out_view/tuple_impls.ax`, exact stdout). A grep for
remaining `= *self` destructures in std found only scalars / `Str` view
copies.

## Tests

- `tests/ui/move_out_view/`: 15 `.ax` files, one form per file (the own
  checker reports one body per program), each with
  `//~ ERROR AX_MOVE_OUT_OF_PLACE` at the move, plus `help.test`,
  `field_help.test`, `generic_help.test` pinning the exact message/help.
- `tests/run/move_out_view/valid.ax` and `tuple_impls.ax` as above.

## Verification (snapshot `build-snap-T589`, Linux, `python3`, `-j 2`)

- `python3 tools/build_axiomc.py --stage 3`: **FIXED-POINT (O1) OK**
  sha256 `4ffae08b5d192a145b063e49ba4708e28ba01e72b8dc10cadcb62b0da4e76263`
  (8032120 bytes), stage peaks 861.3–861.6 MB.
- Targeted + affected axtest (`move_out_view match_view read_only_writes
  enum_drop array_move trait_default_own closure_default_method ui/cap
  ui/closure ui/own instance_move_check copy_generic derive_bodies
  tuple_expr_names array_copy exhaust_tuple closure_capture`):
  **TOTAL 1103 PASS 1084 FAIL 1 SKIP 18, WEAK-NATIVE 0**. The single fail
  is the blocker below.
- Smoke: **TOTAL 59 PASS 54 FAIL 0 SKIP 5** (WEAK-NATIVE 1, pre-existing
  smoke pick).
- `tools/archcheck.py`: 511 files, 0 violations. `harness_check.py`:
  HARNESS OK. `docs/` untouched, nothing committed or pushed.

## Round 1 (architect unblock)

Architect extended `paths:` with
`tests/ui/match_view/mut_binding_through_view_help.test`; its one-line help
expectation now pins the new wording including `view(q)`. Re-verified in
snapshot `build-snap-T589`: targeted `move_out_view match_view` TOTAL 88
PASS 88 FAIL 0 (WEAK-NATIVE 0); smoke TOTAL 61 PASS 56 FAIL 0 SKIP 5;
archcheck 511 files, 0 violations.

## Round 2 (QA FAIL fix)

QA round 1 taskgate found two existing tests that themselves moved a type
parameter out of a `view`, now correctly rejected; the architect extended
`paths:` with `tests/run/derive_trait_method` and
`tests/run/layout_fwd_pointee`. Neither test was baselined and the check was
not weakened:

- `tests/run/derive_trait_method/derive_and_ops.ax`: the inherent
  `G<T>::clone` moved `self.v` out of `view<G<T>>`. It now lives in its own
  `impl<T: Clone> G<T>` block and clones the field (`self.v.clone()`), so the
  inherent method still exists for `G<M>` with the same name and signature
  and the derived-body dispatch intent (trait method, not inherent) is
  unchanged — the `INHERENT_GEN_CLONE` marker still catches a wrong dispatch.
- `tests/run/layout_fwd_pointee/fwd_generic_cycle.ax`: `gtree_leaf_val`
  returned the pattern payload `v` moved out of the matched place. It now
  takes `T: Copy` (the only instantiation is `u64`), so the payload read is a
  copy; the generic cyclic-enum layout intent is unchanged.

Re-verified in snapshot `build-snap-T589` (refreshed, bundles regenerated):
targeted `derive_and_ops fwd_generic_cycle move_out_view match_view` TOTAL 94
PASS 92 FAIL 0 SKIP 2, WEAK-NATIVE 0; the two fixed ids alone with
`--no-cache` TOTAL 6 PASS 4 FAIL 0 SKIP 2; smoke TOTAL 58 PASS 53 FAIL 0
SKIP 5; archcheck 511 files, 0 violations; harness OK.

## Blocker (round 0, resolved)

`tests/ui/match_view/mut_binding_through_view_help.test` pins the old
pattern-payload help text:

```
help: bind `q` without `mut` and only read it, or copy it with `q.clone()`
```

The new help (REQ-OWNER-014: name the exact replacement, including the
`view(q)` read that ADR-0067 rule 1 requires) is:

```
help: bind `q` without `mut` and only read it, read it through `view(q)`, or copy it with `q.clone()`
```

That test file is outside T589 `paths:`
(`compiler/own, compiler/diag, compiler/mir/drop.ax, std,
tests/run/move_out_view, tests/ui/move_out_view`), so it was not edited.
Asking the architect to extend `paths:` to that one file so its one-line
help expectation can be updated; the alternative is reverting the help
wording, which would drop the `view(q)` replacement from the diagnostic.
Everything else above is complete and green.

## Files changed

- compiler/own/init.ax
- std/core/cmp.ax
- std/core/hash.ax
- tests/run/derive_trait_method/derive_and_ops.ax
- tests/run/layout_fwd_pointee/fwd_generic_cycle.ax
- tests/run/move_out_view/tuple_impls.ax
- tests/run/move_out_view/valid.ax
- tests/ui/move_out_view/aggregate_return.ax
- tests/ui/move_out_view/closure_capture.ax
- tests/ui/move_out_view/deref.ax
- tests/ui/move_out_view/field.ax
- tests/ui/move_out_view/field_help.test
- tests/ui/move_out_view/generic_dup.ax
- tests/ui/move_out_view/generic_help.test
- tests/ui/move_out_view/generic_stored.ax
- tests/ui/move_out_view/generic_whole.ax
- tests/ui/move_out_view/help.test
- tests/ui/move_out_view/index.ax
- tests/ui/move_out_view/local_view.ax
- tests/ui/move_out_view/method.ax
- tests/ui/move_out_view/mut_view_holder.ax
- tests/ui/move_out_view/pattern_eat.ax
- tests/ui/move_out_view/pattern_nested.ax
- tests/ui/move_out_view/pattern_return.ax
- tests/ui/move_out_view/stored_view.ax
- tests/ui/match_view/mut_binding_through_view_help.test

STATUS: COMPLETE round=2
