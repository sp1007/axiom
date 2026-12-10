# T514g report — returned views through closure calls (ADR-0059 D2)

## Summary
SPEC-11 AXS-CAP-010 call-site root set rule 3 now covers closure calls (ADR-0059 D2):
- A closure call whose result contains a view reborrows every view-containing argument.
- When the closure's captured environment holds a view, the closure value itself is one more root.
- Closure bodies are exempt from the single-root rule: every view parameter and every captured view is ROOT.

The T514d QA Follow-up 2 repro is now `AX_CAP_CONFLICT_READ`. The T514f generic and fn-value behaviour is unchanged.

## Design
- `compiler/own/init.ax`
  - `rv_type_has_view_depth` (`own_type_has_view`): a `TY_CLOSURE` contains a view when a capture is by
    `view`/`mut_view` or a captured value's type contains one. A `mut_view` capture counts as `mut`.
    - So a view-capturing closure is view-containing everywhere: as an aggregate operand, as a generic argument
      (A1: `apply<F: Fn>(f: F, v: view<u32>) -> view<u32>` roots the result in `f` as well), and under rules 2 and 3.
  - `rv_term_call_roots`: a callee local of closure type goes to `rv_closure_call_roots`. This is rule 3 over the
    closure type's own parameter types. The lifted fn type has the captures as leading parameters, and those are
    not call arguments.
  - `rv_term_callee_root_vk`: the callee operand is itself a root, with a view kind, in two cases:
    - (a) a whole-local closure whose result has a view and whose environment has a view;
    - (b) a projected callee (`(h.f)()`, a closure held in a struct field) whose call result has a view and whose
      base local's type has a view. This is conservative: the whole holder stays borrowed.
  - `own_mark_returned_view_calls` marks `terminator.func.place.view_kind` and the destination.
    `rv_call_result_prov` unions the callee operand's provenance into the result.
  - `own_body_returned_view_roots`: a closure body is recognised by its lifted closure symbol, in
    `[0x40000000, 0x50000000)` (from `it.symbol` or `body.sym`). In it, every parameter whose type contains a view
    is ROOT, capture parameters included. A view of a by-copy capture or of a closure local stays non-root, so it is
    still `AX_CAP_OUTLIVES_OWNER`.
  - `rv_ref_prov`: `_d = &_v`, where `_d` has the same interned type as `_v`, keeps `_v`'s provenance (see the
    reborrow note under `cap.ax`).
- `compiler/own/cap.ax`
  - `cap_call_root_local_at`: the marked callee operand is the last root after the arguments. Its capabilities (the
    closure aggregate's captured `Ref`s) flow into the destination with `CAP_VK_RETURNED` live-range semantics. The
    T514f slot widening, dedup and overflow rerun apply unchanged.
  - `cap_is_inline_call_arg_closure`: an inline closure literal passed as a *root* argument of a call whose result is
    marked is no longer skipped. Its aggregate now carries the captured capabilities, which closes
    `apply(|b| -> view<u32> { view(s.y) }, view(x))`. Unmarked calls behave exactly as before.
  - `cap_ref_is_reborrow` (new): the MIR builder lowers a by-view capture of a view variable as `_d = &_v`, typed
    like `_v` itself. That is a reborrow of `*_v`, not a borrow of the local `_v`.
    - The fast dataflow now copies `_v`'s capabilities into `_d`, as a copy would.
    - Without this, a nested closure (`inner` capturing the outer closure's captured view) was a false
      `AX_CAP_OUTLIVES_OWNER` in the outer body once closure calls carried roots.
    - A real `view(v)` of a view local has type `view<view<..>>`, never `typeof v`, so it is unaffected.
- `compiler/own_mir_verify/session.ax`: `session_stored_view_check` skips lifted closure items, which are exempt
  from the definition-site single-root rule. In practice closure items have no HIR return-type node, so no existing
  verdict changes; the guard makes the exemption explicit.

## Tests
- `tests/ui/cap_return_view_closure/`. The base column is HEAD 3737aad without T514g; base gives "accepted" or a
  wrong-site diagnostic for every case this task fixes.

  | Test | Expected | Base |
  |---|---|---|
  | `closure_mut_param_conflict_read` (canonical repro) | `AX_CAP_CONFLICT_READ` | accepted |
  | `closure_two_params_outlives` | definition accepted; `AX_CAP_OUTLIVES_OWNER` at the call | rejected at the definition |
  | `closure_capture_view_conflict_mut` | `AX_CAP_CONFLICT_MUT` | same; the closure local already held the capture |
  | `closure_capture_view_outlives` (closure value as a root) | `AX_CAP_OUTLIVES_OWNER` | accepted |
  | `closure_result_dead_ok` (result dead before the re-borrow, two-param closure) | no diagnostic | rejected at the definition |
  | `qa_closure_two_mut_params_conflict_read` | `AX_CAP_CONFLICT_READ` | — |
  | `qa_closure_view_of_by_value_capture` (`view(a)` of a by-copy capture, in the closure body) | `AX_CAP_OUTLIVES_OWNER` | — |
  | `qa_nested_closure_outlives` (adversarial: nested closure) | `AX_CAP_OUTLIVES_OWNER` | accepted |
  | `qa_struct_held_closure_outlives` (adversarial: closure in a struct field, `(h.f)()`) | `AX_CAP_OUTLIVES_OWNER` | accepted |
  | `qa_generic_apply_closure_outlives` (adversarial: closure passed to a generic fn) | `AX_CAP_OUTLIVES_OWNER` | accepted |
  | `qa_generic_apply_inline_closure_outlives` (adversarial: inline closure literal to a generic fn) | `AX_CAP_OUTLIVES_OWNER` | accepted |

- `tests/run/cap_return_view_closure/closure_views_into_fields.ax`:
  - Covers two-param view closures whose results go into `Pair` struct fields.
  - Covers a `mut_view`-returning closure; the owner observes the write (`write=9`).
  - Covers a by-view capture, a closure passed to generic `apply`, and a closure held in `Holder<F>`.
  - Exact `stdout:` and `exit: 38`.

## Results
All runs use snapshot `build-snap-T514g` (HEAD 3737aad + the T514g change set) and the compiler
`build-T514g/build/axiomc2.exe`.

- **Build.** `python tools/build_axiomc.py --root build-snap-T514g --out build-T514g/build`:
  - `FIXED-POINT (O1) OK` (sha256 bdff74c2…), `STAGE0-GUARD OK` (incl. Xin chào thế giới), `BUILD-AXIOMC OK`.
  - Stages 2 and 3 compiled all of `compiler/` and the std modules it uses under the new rules. Nothing was
    rejected, so there is no file:line to list.
- **Acceptance run.** Command: `axtest -j 2 --no-cache --exclude-requires axiom0-internal --baseline
  _workspaces/baseline-failures.txt`, with filters `ui/cap`, `run/cap`, `ui/closure`, `run/closure`,
  `selfhost/own/`, `selfhost/own_mir_verify/`, `selfhost/cap/`, `verify/own`.
  - `ui/cap` and `run/cap` also cover `cap_return_view`, `cap_return_view_generic` and `cap_return_view_closure`.
  - Result: **TOTAL 193 PASS 193 FAIL 0**, BASELINE OK.
  - WEAK-NATIVE 18, all in pre-existing tests.
- **Task tests and selfhost groups, verbose run** (`-v --no-cache`): **TOTAL 28 PASS 28**, WEAK-NATIVE 0.
  - All 11 new ui tests pass.
  - `closure_views_into_fields` passes in interp, native and native-O1.
  - The selfhost groups pass: `selfhost/own` (`bundles_current`, `qa_own_init` in 3 modes), `selfhost/cap`
    (`bundles_current`, `qa_own_cap` in 3 modes) and `selfhost/own_mir_verify` (`bundles_current`, `qa_own_mir_diff_interp`
    in 3 modes, `qa_own_mir_diff_native` native and native-O1).
- **Mutation check.** In the snapshot copy I changed `write=9` to `write=8` in `closure_views_into_fields.ax`.
  - All 3 modes FAIL with "stdout differs at byte 23".
  - After restoring, the file is byte-identical to the main tree (`cmp`).
- **Smoke.** `axtest -j 2 --smoke` (seed 1426727175): **TOTAL 59 PASS 59 FAIL 0**, BASELINE OK.
  - WEAK-NATIVE 3, all pre-existing.
- **archcheck.** 270 files, 0 violations.
- **Verdict changes in existing tests.** None. Every test under `tests/ui/cap_return_view_generic` and
  `tests/run/cap_return_view_generic` passes, so the T514f behaviour holds.

## Notes / follow-ups
- Conservatism:
  - A closure whose environment holds a view keeps its captured owners borrowed for the result's live range. This
    happens even when the result actually derives only from a parameter (the result is assumed to come from the
    environment).
  - A projected callee `(h.f)()` roots the whole holder local when the holder's type contains a view.
  - Both cases only add borrows.
- Pre-existing behaviour, not changed:
  - A named closure local that captures by view holds that capability as a plain (scope-long) view local, as at
    HEAD. `closure_capture_view_conflict_mut` was therefore already rejected at the base; it now also gets a
    returned-view root.
  - The positive cases in `closure_result_dead_ok` use non-capturing closures for this reason.
- Projected call destinations (`h.v = f(..)`) are still not rooted. That is ADR-0059 A3, task T514l. The run test
  stores closure results into struct fields through aggregate construction (`Pair { a: f(..), .. }`).
- `cap_ref_is_reborrow` documents a MIR-builder quirk: a by-view capture of a view variable is emitted as `&_v` but
  typed like `_v`. The fix belongs in `compiler/mir` (emit `&(*_v)`), which is outside this task's paths. The own
  checker now handles both forms.

## Files changed (round 0, superseded below)
- compiler/own/init.ax
- compiler/own/cap.ax
- compiler/own_mir_verify/session.ax
- tests/ui/cap_return_view_closure/closure_mut_param_conflict_read.ax
- tests/ui/cap_return_view_closure/closure_two_params_outlives.ax
- tests/ui/cap_return_view_closure/closure_capture_view_conflict_mut.ax
- tests/ui/cap_return_view_closure/closure_capture_view_outlives.ax
- tests/ui/cap_return_view_closure/closure_result_dead_ok.ax
- tests/ui/cap_return_view_closure/qa_closure_two_mut_params_conflict_read.ax
- tests/ui/cap_return_view_closure/qa_closure_view_of_by_value_capture.ax
- tests/ui/cap_return_view_closure/qa_nested_closure_outlives.ax
- tests/ui/cap_return_view_closure/qa_struct_held_closure_outlives.ax
- tests/ui/cap_return_view_closure/qa_generic_apply_closure_outlives.ax
- tests/ui/cap_return_view_closure/qa_generic_apply_inline_closure_outlives.ax
- tests/run/cap_return_view_closure/closure_views_into_fields.ax

STATUS: COMPLETE round=0 (superseded)

## Fix round 1

QA round 0 (`_workspaces/reports/T514g-qa.md`) found F1: the workaround turned a *mutable* re-capture into a plain
copy, which let two aliases of `x` stay live at the same time, one of them exclusive.

### F1: a `mut` re-capture is an exclusive reborrow of `*_v`
- **The problem.** A nested closure that captures the outer closure's view or `mut_view` capture `_v` is lowered as
  `_d = &_v` / `_d = &mut _v`, with `_d` typed like `_v`. Round 0 read both forms as a copy of `_v`'s capabilities.
  For the `mut` form that lost the exclusive borrow: a later `view(x)` or `mut_view(x)` (= `&(*_v)`) while the inner
  closure was still live went unreported.
- **Shared re-capture.** `compiler/own/cap.ax` `cap_ref_is_reborrow` now matches only *shared* re-captures
  (`borrow_kind != MIR_BORROW_MUT`). Those still copy `_v`'s capabilities. QA judged this sound.
- **`mut` re-capture.** The new `cap_ref_is_mut_recapture` matches `_d = &mut _v` typed like `_v`.
  - The fast dataflow gives `_d` a fresh `mut` capability on the place `(*_v)`: an exclusive reborrow of the
    captured data. `FastCapCtx.deref_proj` is one shared `[Deref]` projection, allocated and freed per
    `cap_fast_run`.
  - A later `&(*_v)` / `&mut (*_v)` overlaps `(*_v)`, so it is again `AX_CAP_CONFLICT_READ` / `AX_CAP_CONFLICT_MUT`,
    as at HEAD.
  - Storing the capability into the return place is a reborrow of the caller's data. `cap_store_outlives` already
    exempts deref places.
  - I chose this over simply reverting the `mut` form to the HEAD path (a borrow of the local `_v`). The HEAD path
    would make an outer closure that returns a nested `mut_view`-capturing closure's result a false
    `AX_CAP_OUTLIVES_OWNER`, now that closure calls carry roots: `_0 = inner()` would carry a capability whose owner
    is the outer closure's own capture slot `_1`. The regression test `nested_mut_recapture_returned_ok` covers this.
- **Provenance.** `compiler/own/init.ax` `rv_ref_prov` is unchanged in behaviour; only its comment changed.
  - Provenance only records *whose* data a returned view points into, and for both forms that is `*_v`.
  - It plays no part in conflict checking. Aliasing is handled in `cap.ax` by the exclusive capability above.
- **Out of scope.** `compiler/mir` is untouched, as instructed. The real fix (emit `&(*_v)`) is QA Follow-up 1. That
  fix would also resolve the runtime miscompile of nested captures that QA found. Once it lands, both special cases
  can be removed.

### Tests
- The QA tests `qagate_nested_mut_capture_conflict_read` (`AX_CAP_CONFLICT_READ`) and
  `qagate_nested_mut_capture_conflict_mut` (`AX_CAP_CONFLICT_MUT`) now pass unchanged.
- All other `qagate_*` tests, all of my own tests, `cap_return_view_generic` and the acceptance dirs pass.
- New regression test: `tests/ui/cap_return_view_closure/nested_mut_recapture_returned_ok.ax`. An outer closure
  returns the result of a nested closure that re-captures by `mut_view`; it is accepted with no diagnostic.

### Results
All runs use snapshot `build-snap-T514g` (HEAD b69bb06 + the change set) and the compiler
`build-T514g/build/axiomc2.exe`.

- **Build.** `python tools/build_axiomc.py --root build-snap-T514g --out build-T514g/build`:
  - `FIXED-POINT (O1) OK` (sha256 54471de3…), `STAGE0-GUARD OK` (incl. Xin chào thế giới), `BUILD-AXIOMC OK`.
  - Nothing in `compiler/` or `std/` is rejected.
- **Acceptance run.** Command: `axtest -j 2 --no-cache -v --exclude-requires axiom0-internal --baseline
  _workspaces/baseline-failures.txt`, with filters `ui/cap`, `run/cap`, `ui/closure`, `run/closure`,
  `selfhost/own/`, `selfhost/own_mir_verify/`, `selfhost/cap/`, `verify/own`.
  - Result: **TOTAL 202 PASS 202 FAIL 0**, BASELINE OK.
  - All 9 `qagate_*` tests pass.
  - The selfhost groups pass: `selfhost/own`, `selfhost/cap` and `selfhost/own_mir_verify`, 14 results in all, each
    group's `bundles_current` included.
  - WEAK-NATIVE 18: all in the pre-existing `run/closure/*` tests. The task's own tests have none.
- **Regression test.** `nested_mut_recapture_returned_ok`: PASS.
- **Smoke.** `axtest -j 2 --smoke` (seed 1566536132): **TOTAL 57 PASS 57 FAIL 0**, BASELINE OK.
  - WEAK-NATIVE 3, all pre-existing.
- **archcheck.** 270 files, 0 violations.

## Files changed
- compiler/own/init.ax
- compiler/own/cap.ax
- compiler/own_mir_verify/session.ax
- tests/ui/cap_return_view_closure/closure_mut_param_conflict_read.ax
- tests/ui/cap_return_view_closure/closure_two_params_outlives.ax
- tests/ui/cap_return_view_closure/closure_capture_view_conflict_mut.ax
- tests/ui/cap_return_view_closure/closure_capture_view_outlives.ax
- tests/ui/cap_return_view_closure/closure_result_dead_ok.ax
- tests/ui/cap_return_view_closure/qa_closure_two_mut_params_conflict_read.ax
- tests/ui/cap_return_view_closure/qa_closure_view_of_by_value_capture.ax
- tests/ui/cap_return_view_closure/qa_nested_closure_outlives.ax
- tests/ui/cap_return_view_closure/qa_struct_held_closure_outlives.ax
- tests/ui/cap_return_view_closure/qa_generic_apply_closure_outlives.ax
- tests/ui/cap_return_view_closure/qa_generic_apply_inline_closure_outlives.ax
- tests/ui/cap_return_view_closure/nested_mut_recapture_returned_ok.ax
- tests/run/cap_return_view_closure/closure_views_into_fields.ax

STATUS: COMPLETE round=1
