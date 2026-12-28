# T588 report — patterns through a view read the payload in place (rounds 0, 1 and 2)

## Result
SPEC-11 AXS-CAP-012 rules 4 and 5 work for `match`, `if let`, `while let` and `let ... else`. `match p.r { Option.Some(q) => q.x, ... }` moves nothing and
needs no `view(...)`; `match view(p.r)` / `match p` bind `Copy` / `view<F>` / `mut_view<F>`.

## Existing tests changed
The coordinator added these files to `paths:` and applied the patch; QA derives the new drop order independently from rule 4.
- `tests/run/own_mut_view_fields/match_field_reinit_drop.ax`, `qa_adv_drop_paths.ax`: a binding `g` that is never used by value is in place, so
  `self.guard = ...` drops the old value at the overwrite instead of at the end of the arm. Each value is still dropped once.
- `tests/mir/derive_bodies/enum_eq.mir`: most by-value copies `_4 = copy (*_1)` of the scrutinee in the derived `eq` are gone.
- `tests/perf/memory/stage1_stubs.txt`: recorded again with `tools/bootstrap.py --record-stage1-stubs`, not edited by hand. It was already stale at HEAD (stub #00457).

## How it works
- typeck (`check/patterns.ax`): peels the view layers of the scrutinee and picks the binding type; `exhaust.ax` peels them too.
- MIR (`lower/control.ax`, `lower/patterns.ax`): a place behind a view is matched in place. A non-`Copy` binding becomes a hidden `view` of the payload, and its uses go
  through the `Deref`. Through `mut_view`s only, a by-value use (or a `mut` binding) moves the payload when the pattern matches, as before
  (round 1: not out of an array element).
- `own/cap.ax`: overwriting the place while the binding is live is `AX_CAP_CONFLICT_MUT` with the help "move it out first: `let r = q`" (round 1: `q.clone()` for an element).
- `mir/drop.ax`: drop flags for places behind a view now also cover single payload fields of an enum.

MIR of `match p.r` with `p: view<H>`, then of `match p` with `p: mut_view<Option<R>>` (no move of scrutinee or payload):
```
_2 = discriminant((*(_1)).0);  switchInt(copy _2) -> [1: bb3, ...]
_3 = &(*(((_1)).0 as variant#1)).0;   _0 = copy (*(_3)).0;
---
_3 = &mut (*((_1) as variant#1)).0;   (*(_3)).0 = const 3;
```

## Found and fixed on the way
- Leak, also present before T588: `match h.r { Some(P { a, b: _ }) => { let z = a; h.r = None } }` never dropped `b` (`partial_payload_moves.ax`).
- Regression of the first version: `match o` inside a closure on a captured `o` was treated as behind a view, so `o` was dropped twice. The implicit
  dereference of a capture no longer counts (`closure_scrutinee.ax`, existing `closure_capture/form_*`).
- Regression of the first version: a guard that writes a drop-free scrutinee changed which later arm matched (`guard_writes_scrutinee.ax`).

## Decisions
- `Copy` scrutinees, and drop-free ones when a guard may write and no arm binds a non-`Copy` payload, are read once into a temporary, as before.
- When a guard moves a binding, the scrutinee keeps its temporary, so the existing errors at the guard stay. T589 has to handle this case.
- A view derived from the binding by a method call and used after the overwrite reports `AX_CAP_OUTLIVES_OWNER`, as for an explicit view.

## Not covered
- `|` patterns that bind names are rejected by the resolver (`AX_NAME_DUPLICATE_BINDING`, task T599h), so the in-place code for them is untested.
- A guard that writes a scrutinee which is droppable or has a non-`Copy` binding still changes what later arms see. For droppable ones this was already so.

## Checks (round 0; the build, memgate and stub figures are replaced by round 1 below)
- Official build, reduced stage-1 bundle, every stage rebuilt from the seed (`--force --seed <cached seed>`, `_workspaces/tmp/T588-build6.log`): `FIXED-POINT (O1) OK`, sha256 985c61637eddb5ba...; `STAGE0-GUARD OK`.
- memgate `--corpus full` on that build (`_workspaces/tmp/T588-memgate6.log`): PASS, 8 workloads. `b5_selfbuild_O1 | - | - | 1005.5 (+10.5 %) | rss_mb<=1024 | PASS` (early-warning level 970 MB).
- axiom0 stage-1 peak (commit; baseline limit 3634 MB, cap 4608 MB; neither was changed):

  | stub list | HEAD df6737fc | T588 | difference |
  |---|---|---|---|
  | old list, 2282 functions stubbed (stops at stub #00457) | 3859.0 MB | 3868.5 MB (first version of the change) | +9.5 MB |
  | complete bundle | 4940.9 MB | 4951.1 MB | +10.2 MB |
  | new list, 2700 functions stubbed | not measured | 3592.0 MB | - |

  HEAD figures: `_workspaces/artifacts/fullrun-18/build.log`. The excess was in HEAD; T588 adds about 10 MB (0.2 %). The margin to the limit is now 42 MB.
- `match_view own_mut_view_fields mir/derive_bodies closure_capture build/stage1_bundle` with the official `axiomc2.exe` (`_workspaces/tmp/T588-t4.log`): 448 PASS, 0 FAIL,
  WEAK-NATIVE 0.
- `build_axiomc.py` takes stages 2 and 3 from the cache when the inputs match, and memgate then fails `b5_selfbuild_O1` with "no SEED-A/STAGE2/STAGE3 line". `--force` alone
  drops the seed: `axiomc1` then compiles stage 2 and peaks at 1042.7 MB, above the 1024 MB cap. `--force --seed <seed>` measures the default sequence.
- `run/match_view ui/match_view`, quick compiler of the final sources: 28 PASS, 0 FAIL, WEAK-NATIVE 0 (interp, native, native-O1).
- Sweep with the same compiler (`_workspaces/tmp/T588-sweep3.log`: run, ui, std, mir, verify, typeck, modules groups and selfhost mir/own/cap/drop/types/typeck; not the full suite):
  4386 results, 4373 PASS, 4 SKIP, 9 FAIL in 5 files. Three files are those under "Existing tests changed", run before their update. `ui/comptime/static_err.ax` and `ui/numeric/float_bootstrap.ax`
  fail the same way with a cached compiler from before T588; they are not listed in `_workspaces/baseline-failures.txt`.
- `lir/` and `hir/` groups: no failure, run before the last change (the guard-write snapshot).
- The full task gate was not run; it belongs to QA.

## Round 1 (QA gate round 0: F1, F2, F3)

### F1: double drop after a nested `let ... else`
`mb_expr_may_move_syms_ex` looked for by-value uses of an inner binding only inside the match arm. The bindings of `let P = e else {}` live in the statements after it,
so these are scanned too (`mb_match_may_move_syms`). Other forms the scan skipped, now covered: `yield` and `comptime` operands (not tested: no test program uses them), and the body of a closure that captures the
binding by view. Struct, tuple and array literals, `break v`, `if` values, loops and nested `match` were probed and were already right. Test: `run/match_view/let_else_moves.ax`.

### F2: write through a read-only `view`
- `q.set(7)`, `mut_view(q)`, `address_of_mut(q)`, also in a guard, a closure, a nested pattern or a generic instance: `AX_CAP_CONFLICT_MUT` "cannot change `q`, which the pattern
  only reads in place", help "take the matched value as a `mut_view` and write `match mut_view(...)`, or change a copy: `let mut r = q.clone()`".
- `mut q`: AXS-CAP-012 rule 4 counts it as a by-value use, so `q` is a value of its own and never writes to the owner. If the payload needs no drop it is copied out and the
  owner keeps its value. If it needs a drop, `view` cannot give it away: `AX_MOVE_OUT_OF_PLACE`, help "bind `q` without `mut` and only read it, or copy it with `q.clone()`".
  Through `mut_view`s only it moves the payload, as before.
- The check is in `own/init.ax`, in the 1-bit fast path (which decides whether the reporting pass runs) and in the reporting pass. In a generic function the error for `mut q` appears when an
  instance is built, not from `check` alone.
- Tests: `ui/match_view/change_through_view*`, `mut_binding_through_view*`, `run/match_view/mut_binding_is_own_value.ax`.

### F3: a place with an index
`match p.s[i]`, `self.s[i].r`, `p.g[0][i].r` and slice elements are matched in place. The place is built once: the index is evaluated and bounds-checked once and kept in a
temporary, so a guard or arm that changes `i` does not change the element. An element cannot be moved out (SPEC-10 AXS-OWN-008), so a by-value use or `mut q` of a droppable payload is
`AX_MOVE_OUT_OF_PLACE` through a `mut_view` too; before, this compiled and dropped twice. Overwriting the element while `q` is live is `AX_CAP_CONFLICT_MUT` with the help
"copy it first". Tests: `run/match_view/index_places.ax`, `ui/match_view/index_element_move.ax`, `index_overwrite*`.

### Open: one existing test outside `paths:` needs a one-line change
`run/opt_bce/opt_bce_engine.test` passes with the HEAD compiler (build-snap-fullrun-18) and fails with T588. Its probe `tests/run/opt_bce/opt_bce_probe.ax.in` lowers
`match *sv` with `sv: view<State>` (function 16) and expects the discriminant of a loop-local copy, which cannot be hoisted. Rule 4 now reads the
place itself; nothing in that loop writes it, so hoisting is right. The probe wants the hoist too, but only after it has put the source place back itself.
Functions 17-19, where the scrutinee is or may be written, are still not hoisted. Not checked: whether round 0 already failed it.
Patch: `_workspaces/tmp/T588-r1/opt_bce_probe.patch` (`if raw_h {` becomes `if raw_h && fn_seen != 16 {`). Not applied. With a patched copy the whole oracle passes
(`_workspaces/tmp/T588-r1/bce_patched.py`, rc 0). Needed: add the file to `paths:` and apply the patch.

### Not changed, for follow-up
- F4 (a guard that overwrites the matched place) behaves as in round 0.
- By-value use of a droppable payload through a `view` (`eat(q)`, `eat(q.field)`) still compiles and drops twice: T589.
- `p.r.set(7)` with `p: view<K>` and no pattern writes through the `view`, and a closure `|| r.set(7)` on an owned immutable `r` is accepted. Both are the same at HEAD; no task found by me.
- `q.set(7)` on a non-`mut` `q` through a `mut_view` reports the internal-sounding `AX_VERIFY_TYPE_MISMATCH`, as at HEAD.

### Checks (round 1)
- Official build from a fresh snapshot, `--force --seed <cached seed>` (`_workspaces/tmp/T588-r1/build.log`): `FIXED-POINT (O1) OK`, sha256 de34f6b7834b2806...; `STAGE0-GUARD OK`.
- The stub list was stale (`stage-1 stub reached #00559` in the first build) and was recorded again with `--record-stage1-stubs`: 2708 functions.
- memgate `--corpus full` (`_workspaces/tmp/T588-r1/memgate.log`): PASS, 8 workloads. `b5_axiom0_stage1` 3598.2 MB (round 0: 3592.0; baseline limit 3634), `b5_selfbuild_O1`
  1006.8 of 1024 MB (round 0: 1005.5; above the early-warning level 970). No cap changed.
- archcheck: 0 violations. Targeted (`match_view own_mut_view_fields mir/derive_bodies closure_capture build/stage1_bundle`, `--no-cache`, `targeted.log`): 464 PASS, 0 FAIL, WEAK-NATIVE 0.
- Sweep (`sweep.log`; run, ui, std, mir, verify, typeck, modules, lir, hir and selfhost mir/own/cap/drop/types/typeck; not the full suite): 8703 results, 8685 PASS, 14 SKIP,
  4 FAIL, WEAK-NATIVE 114 (not compared with HEAD). Each failure was run again alone: `freestanding_pe_audit`, `build_scaling_o1` and `qa_linux_first_error` also fail with the
  HEAD compiler and are in `_workspaces/baseline-failures.txt`; `opt_bce_engine` is the open point above.
- QA's probes and 21 more (`_workspaces/tmp/T588-r1/go.py`), interp, `-O0` and `-O1`, on the quick compiler of the final sources: the F1-F3 cases give single drops or the errors above.
- The full task gate was not run; it belongs to QA.

## Round 2 (QA gate round 1: F5, F6)

### Fixes
- F5: the types on the path decide, not the root (`mb_scrutinee_view_kind`, `mb_build_scrutinee_place` in `lower/patterns.ax`). The root is evaluated once and its projection is
  matched in place. Any other scrutinee value goes to a marked temporary, and `own/init.ax` rejects a droppable value moved into one out of a `view`
  (`AX_MOVE_OUT_OF_PLACE`, "match the place itself, as in `match p.r`, or copy the value with `.clone()`").
- F6: a guard that matches on `q` again is a use in place (`mb_match_may_move_syms`).
- The `opt_bce` patch of round 1 is applied in the main tree and passes.

### Scrutinee forms
| form | outcome |
|---|---|
| place rooted in a variable, capture, or in-place binding | in place |
| root is a call, method, `if`, `match`, `loop`, block, `unsafe`, `view(..)`, `mut_view(..)`, tuple, array, `?`; a view field, also behind a raw pointer | in place, root evaluated once |
| index or slice on any of these; `*p.opt()` | in place, index evaluated once |
| block or `unsafe` that only contains a place (`match unsafe { p.r }`) | in place |
| `if`, `loop`, block with statements, tuple whose value takes a droppable part out of a `view`; `({ *p }).r` | `AX_MOVE_OUT_OF_PLACE` |
| the same through `mut_view`s only | still a by-value move, T590 |
| by-value use of `q` when the root is not a variable, through `mut_view` | `AX_MOVE_OUT_OF_PLACE`: rule 2 needs a refill and the place has no name. QA expected `eat2 d2 c2` for `z4_cond` c; it is refused instead |
| by-value call argument (`match f(p.r)`) | unchanged, T589 |
| place reached last through a raw pointer | copied, outside rule 4 |
| `Copy`, or drop-free with a guard that may write | read once into a temporary |
| guard that moves a binding | temporary, `AX_MOVE_USE_AFTER_MOVE` at the guard |

Known refusals: `let Option.Some(q) = w(p).v.r else` where the root value itself has a destructor, and `match mut_view(p.mm().e)` (the AXS-CAP-010 gap QA noted), give `AX_CAP_OUTLIVES_OWNER`.

### Checks (round 2, final sources)
- `FIXED-POINT (O1) OK`, sha256 77cf260db60128cfe25d4630a6da9bb6080d923863b9da5e63b43db1a2ce5ccd; `STAGE0-GUARD OK`; stub list recorded again (2711 functions).
- memgate `--corpus full`: PASS, 8 workloads, no cap changed. Stage 1 3592.5 MB, self-build O1 1007.1 of 1024 MB (WARN: above the 970 early-warning level), low-memory 332.0 of 512 MB.
- archcheck: 294 files, 0 violations.
- Targeted, `--no-cache` (`match_view own_mut_view_fields mir/derive_bodies closure_capture build/stage1_bundle run/opt_bce`): 511 PASS, 0 FAIL, WEAK-NATIVE 0.
- Sweep (same filters as round 1): 8719 results, 8701 PASS, 14 SKIP, 4 FAIL, no cached results. It was not hung: the tests were done and axtest was pruning the shared result
  cache (single thread, slow deletes, no output). It ended by itself at 22:43 with a result for every id. No test hung.
  - `freestanding_pe_audit`, `build_scaling_o1`, `qa_linux_first_error`: in `_workspaces/baseline-failures.txt` (T534c, T799v, T799u).
  - `perf/build_scaling/build_scaling.test`: not in the baseline. A timing test (build(600)/build(150) <= 5). Alone it passes 3 of 3 runs. Its script, run 4 times alternating with
    the compiler without T588 (`axiomc2_O1_412ea90cc0688503`), gives ratios 4.54 4.51 4.65 3.32 with T588 and 4.50 4.55 4.29 4.59 without: no difference. The margin to 5 is small, so it can fail again under load.

### The 20 new failures of the first round-2 sweep
All 20 pass in the final sweep. Two causes, both in this change:
- 19 results (`selfhost/verify/qa_verify_mir.ax` in 3 modes, 5 `opt/optir_verify_bounds`, `perf/own_scaling/verify_rows`, 10 `run/opt_*` and `run/perf_contract`): a constant was imported
  from `mir/builder.ax`, which partial compiler bundles leave out. It is now `MIR_SCRUTINEE_TEMP` in `mir/drop.ax`.
- `build/stage1_bundle/full_stage1_parity.test`: axiom0 reads `<` between two field paths in a `while` condition of `own/init.ax` as a generic argument list. The loop is rewritten
  (`STAGE1-PARITY OK`, 48 of 48 builds identical). The reduced bundle stubs that function, so only this test shows the error.

## Files changed
- compiler/mir/builder.ax
- compiler/mir/drop.ax
- compiler/mir/lower/control.ax
- compiler/mir/lower/patterns.ax
- compiler/own/cap.ax
- compiler/own/init.ax
- compiler/types/check/exprs.ax
- compiler/types/check/patterns.ax
- compiler/types/exhaust.ax
- tests/run/match_view/closure_scrutinee.ax
- tests/run/match_view/guard_writes_scrutinee.ax
- tests/run/match_view/inplace_behind_view.ax
- tests/run/match_view/mixed_bindings.ax
- tests/run/match_view/mut_view_move.ax
- tests/run/match_view/partial_payload_moves.ax
- tests/run/match_view/view_scrutinee.ax
- tests/ui/match_view/assign_view_binding_to_value.ax
- tests/ui/match_view/binding_outlives_owner.ax
- tests/ui/match_view/inplace_overwrite_help.test
- tests/ui/match_view/inplace_overwrite_while_live.ax
- tests/ui/match_view/mut_view_binding_conflict.ax
- tests/ui/match_view/non_exhaustive_view.ax
- tests/ui/match_view/write_through_view_binding.ax
- tests/run/own_mut_view_fields/match_field_reinit_drop.ax
- tests/run/own_mut_view_fields/qa_adv_drop_paths.ax
- tests/mir/derive_bodies/enum_eq.mir
- tests/perf/memory/stage1_stubs.txt
- tests/run/match_view/index_places.ax
- tests/run/match_view/let_else_moves.ax
- tests/run/match_view/mut_binding_is_own_value.ax
- tests/ui/match_view/change_through_view.ax
- tests/ui/match_view/change_through_view_help.test
- tests/ui/match_view/index_element_move.ax
- tests/ui/match_view/index_overwrite_help.test
- tests/ui/match_view/index_overwrite_while_live.ax
- tests/ui/match_view/mut_binding_through_view.ax
- tests/ui/match_view/mut_binding_through_view_help.test
- tests/run/opt_bce/opt_bce_probe.ax.in
- tests/run/match_view/qa_partial_deep_loops.ax
- tests/run/match_view/scrutinee_roots.ax
- tests/run/match_view/guard_matches_binding.ax
- tests/ui/match_view/scrutinee_leaves_view.ax
- tests/ui/match_view/scrutinee_leaves_view_help.test
- tests/ui/match_view/scrutinee_leaves_view_root.ax
- tests/ui/match_view/scrutinee_leaves_view_tuple.ax
- tests/ui/match_view/call_root_move.ax
- tests/ui/match_view/call_root_overwrite.ax
- tests/ui/match_view/guard_moves_nested.ax

STATUS: COMPLETE round=2
