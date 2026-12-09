# T514f report — returned-view call-site roots for generic instances and fn values

## Summary
SPEC-11 AXS-CAP-010 "Call-site root set" (ADR-0059 D1) is implemented. A call result now borrows a *set* of root
arguments instead of a single one, and the "first direct view parameter is the receiver" guess is gone from the
call site. The T514d QA Follow-up 1 repro (`keep = pick(view(x), view(y))` with `y` dying) is now
`AX_CAP_OUTLIVES_OWNER`.

## Design
- `compiler/own/init.ax`
  - `rv_call_roots` computes the root set of a call as a parameter bit mask:
    - **Rule 1.** The callee is a fn item whose *declared* return type contains a view. The root is the declared
      single root: the only view parameter, or the receiver (param 0) when there are several.
    - **Rule 2.** The declared return type has no view, but the instantiated one does. Every argument whose
      instantiated type contains a view is a root.
    - **Rule 3.** A call through a fn value, or a callee whose declaration is unknown. The same "every
      view-containing argument" rule applies; with one such argument, that one is the root.
  - Soundness addition to rule 1, consistent with the callee rule the task asks for. When the declared return type
    also mentions a type parameter, every parameter whose declared type mentions a type parameter and whose
    instantiated type has a view is a root too. Example: `fn first_and<T>(a: view<u32>, t: T) -> (view<u32>, T)`
    with `T = view<u32>` would otherwise launder `t`'s view. See the test
    `generic_declared_root_plus_param_outlives`.
  - Finding the declaration (`rv_declared_fn_type`) needed no change to `compiler/mir` or `compiler/types`:
    1. The MIR call constant's symbol is first looked up among the mono instances (`thir_get_mono_engine`;
       `mangled_sym` → `orig_item`). The instance clone is also indexed under its mangled symbol, with the
       *instantiated* type, so it has to be skipped this way.
    2. Otherwise the THIR symbol index `(sym << 3) | 4` built by typeck pass 1a is used.
    3. If neither finds it, rule 3 applies, which is the conservative choice.
  - `own_mark_returned_view_calls` marks every root argument with its view kind: `mut` if its instantiated type has
    a `mut_view`. The destination is marked too.
  - Callee side: `own_body_returned_view_roots(body, thir, it)` replaces the single index.
    - The declared single root comes from the item's declaration. For a monomorphized instance body it comes from
      the generic origin.
    - Every parameter whose declared type mentions a type parameter is also ROOT, never FOREIGN. Without this,
      `pick<view<u32>>` instance bodies were rejected.
    - Bodies without a usable declaration (closures) keep the old local-type rule (T514g).
  - The callee-side provenance through inner calls uses the union over the root set (`rv_call_result_prov`).
- `compiler/own/cap.ax`
  - A local that can hold a capability now owns `width` consecutive slots, so the result of a multi-root call holds
    one capability per root:
    - `width` is 1 in bodies without a multi-root call, so behaviour and cost there are exactly as before.
    - Otherwise `width` is the number of multi-root arguments, capped at 8.
  - Copy, move, aggregate, cast, storage and argument-move all carry or clear every slot.
  - At a call, the capabilities of all root arguments are gathered (`cap_fast_push_root`), including the reborrow
    chain through returned views. Each goes into the destination with `CAP_VK_RETURNED` live-range semantics.
  - Conflict and outlives checks therefore see every root owner. A read root gives read; a `mut_view` root gives
    exclusive.
  - Overflow past 8 capabilities keeps the latest one in the last slot. This is documented in the code and has not
    been reached by any test.
- `compiler/own_mir_verify/session.ax`: unchanged. The new signatures are internal to `compiler/own`.

## Tests
- `tests/ui/cap_return_view_generic/`:

  | Test | Expected |
  |---|---|
  | `generic_pick_outlives` (canonical repro) | `AX_CAP_OUTLIVES_OWNER` |
  | `fn_value_pick_outlives` (`fn(view<u32>, view<u32>) -> view<u32>` holding `pick`) | `AX_CAP_OUTLIVES_OWNER` |
  | `generic_mut_second_root_conflict_read` | `AX_CAP_CONFLICT_READ` (second root) |
  | `generic_mut_first_root_conflict_read` | `AX_CAP_CONFLICT_READ` (first root) |
  | `generic_result_copied_outlives` (multi-root result copied into another local) | `AX_CAP_OUTLIVES_OWNER` |
  | `generic_nested_outlives` (`pick(pick(..), ..)`) | `AX_CAP_OUTLIVES_OWNER` |
  | `generic_declared_root_plus_param_outlives` | `AX_CAP_OUTLIVES_OWNER` |
  | `method_declared_root_ok` (non-generic `get(self: view<Buf>, k: view<u32>)` with `k` dying) | accepted, rule 1 |

- `tests/run/cap_return_view_generic/`:
  - `generic_pick_id_views`: `id` / `pick` / `take_first` with views, a fn value, a nested call and a `mut_view`
    instance.
  - `generic_impl_vec2_of_views`: `impl<T> Vec2<T>` accessors with `T = view<u32>`, plus a generic `choose`.
  - Both check exact `stdout:` and non-zero `exit:` (31 and 20) in interp, native and native-O1.
  - Mutation proof: changing `id=3` to `id=4` in the snapshot copy made all 3 modes FAIL. The file was then
    restored, byte-identical.

## Results (snapshot `build-snap-T514f`, compiler `build-T514f/build/axiomc.exe`)
- `python tools/build_axiomc.py --root build-snap-T514f --out build-T514f/build`:
  `FIXED-POINT (O1) OK` (sha256 b3da12e0…), `STAGE0-GUARD OK`, `BUILD-AXIOMC OK`.
  - The stage-2/3 compiles of `compiler/` and the std modules it uses ran under the stricter rule. No existing
    source in `compiler/` or `std/` is rejected; nothing to list.
- Task tests + affected ids + acceptance dirs + selfhost groups `own`, `own_mir_verify` and `cap`, plus the
  `bundles_current` checks of the bundles embedding `compiler.own.cap`. The 132 ids are in `build-T514f-ids3.txt`;
  the acceptance dirs are `cap_return_view*`, `ui/cap`, `run/cap`, `ui/own`, `ui/closure`.
  - Run: `axtest --no-cache -j 2 --baseline _workspaces/baseline-failures.txt --id-file …`.
  - Result: **TOTAL 180 PASS 180 FAIL 0**, BASELINE OK.
  - WEAK-NATIVE 12: all in pre-existing tests. The task's own run tests report WEAK-NATIVE 0.
- Smoke: `axtest -j 2 --smoke` (seed 442372889): **TOTAL 57 PASS 57 FAIL 0**, BASELINE OK. WEAK-NATIVE 3, all
  pre-existing.
- `python tools/archcheck.py`: 270 files, 0 violations.
- Existing tests whose verdict changed: none.

## Notes / follow-ups
- Conservatism:
  - When the declaration of a generic instance cannot be found, every view argument is a root (rule 2/3). This
    happens on the non-prepared mono path, whose instance symbols are not indexed.
  - This only rejects programs where several view arguments are passed and one owner dies early. It is never
    unsound.
- Closures (`TY_CLOSURE` callees) are unchanged and left to T514g. Direct owner access is left to T514h.
- `dyn` / fn-pointer calls now use rule 3, i.e. every view argument is a root. No existing test or compiler/std
  source was affected.

## Files changed (round 0, superseded below)
- compiler/own/init.ax
- compiler/own/cap.ax
- tests/ui/cap_return_view_generic/generic_pick_outlives.ax
- tests/ui/cap_return_view_generic/fn_value_pick_outlives.ax
- tests/ui/cap_return_view_generic/generic_mut_second_root_conflict_read.ax
- tests/ui/cap_return_view_generic/generic_mut_first_root_conflict_read.ax
- tests/ui/cap_return_view_generic/generic_result_copied_outlives.ax
- tests/ui/cap_return_view_generic/generic_nested_outlives.ax
- tests/ui/cap_return_view_generic/generic_declared_root_plus_param_outlives.ax
- tests/ui/cap_return_view_generic/method_declared_root_ok.ax
- tests/run/cap_return_view_generic/generic_pick_id_views.ax
- tests/run/cap_return_view_generic/generic_impl_vec2_of_views.ax

STATUS: COMPLETE round=0

## Fix round 1

QA round 0 (`_workspaces/reports/T514f-qa.md`) found three soundness gaps, F1–F3. All three are fixed. The QA tests
in `tests/ui/cap_return_view_generic/` and `tests/run/cap_return_view_generic/qa_valid_shapes.ax` pass unchanged.

### F1: callee and caller root sets now match
- `compiler/own/init.ax` `rv_call_roots`, rule 1: the caller's root set is the declared single root plus every
  parameter whose declared type mentions a type parameter and whose instantiated type has a view.
- It no longer depends on whether the declared return type mentions a type parameter.
- This is the same set the callee side (`own_body_returned_view_roots`) treats as ROOT.
- Regression test: `qa_generic_method_trait_param_outlives` (`t.get()` through a trait bound) now gives
  `AX_CAP_OUTLIVES_OWNER`.
- The architect still needs to amend SPEC-11 AXS-CAP-010 / ADR-0059 D1 rule 1 to state this. QA requested this as a
  follow-up.

### F2: a root is never dropped when the slot row overflows
- `compiler/own/cap.ax` `cap_fast_push_root`:
  - Duplicate capabilities are merged (same `Ref` place; exclusive wins).
  - When a call has more distinct root capabilities than slots, the function sets `FastCapCtx.overflowed`. It no
    longer overwrites the last slot.
- The slot dataflow now lives in `cap_fast_run`:
  - `own_cap_check` starts with `width` = the multi-root argument count, at most 8.
  - On overflow it reruns without reporting, doubling the width up to `ref_count`.
- Why `ref_count` slots are always enough: every capability is a copy of the place of one whole-local `Ref`
  statement, so a duplicate-free root list can never exceed `ref_count`.
- Bodies without multi-root calls still use width 1, so their cost is unchanged.
- Regression test: `qa_nine_roots_outlives` now gives `AX_CAP_OUTLIVES_OWNER`.
- Aggregate fill was not changed. That is the pre-existing multi-view aggregate follow-up, left to the architect.

### F3: a call through a fn pointer in a struct field gets rule-3 roots
- `rv_term_call_roots`: when the callee operand is a projected place (`(ops.f)(..)`) and has no fn type, rule 3
  applies if the destination local's type contains a view. Every argument whose operand type contains a view
  becomes a root.
- The root view kind is now taken from the callee's parameter type when it is known, otherwise from the argument
  operand's type (`rv_root_arg_type`).
- Regression test: `qa_fn_field_call_outlives` now gives `AX_CAP_OUTLIVES_OWNER`.

### Results (snapshot `build-snap-T514f`, compiler `build-T514f/build/axiomc.exe`)
- `python tools/build_axiomc.py --root build-snap-T514f --out build-T514f/build`: `FIXED-POINT (O1) OK`
  (sha256 da10f3c7…), `STAGE0-GUARD OK`, `BUILD-AXIOMC OK`.
  - The stage-2/3 compiles ran under the new rules and reject nothing in `compiler/` or `std/`.
- Task tests, affected ids, acceptance dirs (`cap_return_view*`, `ui/cap`, `run/cap`, `ui/own`, `ui/closure`) and
  selfhost groups `own`, `own_mir_verify`, `cap` (125 ids, `build-T514f-ids4.txt`):
  - **TOTAL 169 PASS 169 FAIL 0**, BASELINE OK.
  - WEAK-NATIVE 12, all in pre-existing tests.
- The remaining round-0 affected ids, the `verify/*` set derived from `compiler/own_mir_verify/session.ax`
  (20 ids): **TOTAL 26 PASS 26 FAIL 0**.
- `cap_return_view` filter alone, with the stage-1 compiler: TOTAL 70 PASS 70. This includes all 12 QA ui tests and
  `qa_valid_shapes` in 3 modes.
- Smoke (seed 2435042603): **TOTAL 57 PASS 57 FAIL 0**, BASELINE OK. WEAK-NATIVE 3, all pre-existing.
- archcheck: 270 files, 0 violations.
- No existing test changed verdict.

### Not taken on (pre-existing, for the architect per the QA report)
- Projected call destination.
- Multi-view aggregates.
- The `affected_map` rows.
- Method values.

## Files changed
- compiler/own/init.ax
- compiler/own/cap.ax
- tests/ui/cap_return_view_generic/generic_pick_outlives.ax
- tests/ui/cap_return_view_generic/fn_value_pick_outlives.ax
- tests/ui/cap_return_view_generic/generic_mut_second_root_conflict_read.ax
- tests/ui/cap_return_view_generic/generic_mut_first_root_conflict_read.ax
- tests/ui/cap_return_view_generic/generic_result_copied_outlives.ax
- tests/ui/cap_return_view_generic/generic_nested_outlives.ax
- tests/ui/cap_return_view_generic/generic_declared_root_plus_param_outlives.ax
- tests/ui/cap_return_view_generic/method_declared_root_ok.ax
- tests/ui/cap_return_view_generic/qa_generic_method_trait_param_outlives.ax
- tests/ui/cap_return_view_generic/qa_nine_roots_outlives.ax
- tests/ui/cap_return_view_generic/qa_fn_field_call_outlives.ax
- tests/ui/cap_return_view_generic/qa_fn_field_copied_outlives.ax
- tests/ui/cap_return_view_generic/qa_fn_value_mut_conflict_read.ax
- tests/ui/cap_return_view_generic/qa_generic_calls_generic_outlives.ax
- tests/ui/cap_return_view_generic/qa_generic_method_outlives.ax
- tests/ui/cap_return_view_generic/qa_generic_struct_wrap_outlives.ax
- tests/ui/cap_return_view_generic/qa_option_of_view_outlives.ax
- tests/ui/cap_return_view_generic/qa_recursion_outlives.ax
- tests/ui/cap_return_view_generic/qa_three_type_params_outlives.ax
- tests/ui/cap_return_view_generic/qa_tuple_ret_outlives.ax
- tests/run/cap_return_view_generic/generic_pick_id_views.ax
- tests/run/cap_return_view_generic/generic_impl_vec2_of_views.ax
- tests/run/cap_return_view_generic/qa_valid_shapes.ax

STATUS: COMPLETE round=1
