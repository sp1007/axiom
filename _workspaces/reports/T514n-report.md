# T514n report

## Summary
Implemented SPEC-11 AXS-CAP-010 ("Views stored through a `mut_view` argument") and ADR-0059 amendment A4 in `compiler/own/init.ax` and `compiler/own/cap.ax`:

1. **Call-site and drop-site annotations (`compiler/own/init.ax`)**:
   - Extended `rv_type_has_view_depth` -> `rv_type_has_view_ext(thir, id_v, mut_only, include_ptr, depth)` to also check `TY_SLICE`, generic type arguments (`args`) on `TY_STRUCT` / `TY_ENUM` (so `Vec<view<T>>`, `Vec<Closure>`, `Box<view<T>>` are recognized as view-containing containers), and a single-hop `TY_PTR` when `include_ptr == true` (for raw-pointer-backed view containers without traversing cyclic pointer graphs). Bare raw pointers remain non-view under `own_type_has_view` (AXS-CAP-008).
   - Added `rv_type_has_mut_view_container` to recognize any instantiated argument (or closure callee) whose type is or contains `mut_view<C>` with `C` containing a view type (including closures whose environment holds a view).
   - Updated `rv_root_arg_type` to also read `TY_CLOSURE.param_types`.
   - In `own_mark_returned_view_calls`:
     - Annotated `MIR_STMT_DROP` / `MIR_TERM_DROP` places whose type is a view-containing container with `CAP_PLACE_DROP_CONTAINER` (`16u8`) so dropping a container is not treated as a use of the viewed owners (AXS-CAP-009).
     - Annotated every `MIR_TERM_CALL` that has at least one `mut_view<C>` destination argument (or closure callee) and at least one other view-containing argument (or closure callee) with `CAP_PLACE_WB_DST` (`4u8`) and `CAP_PLACE_WB_SRC` (`8u8`) on `MirPlace.view_kind` (disjoint from the low 2 returned-view root bits `CAP_PLACE_VK_MASK = 3u8`).

2. **Write-back, transitivity, and container-drop liveness (`compiler/own/cap.ax`)**:
   - **(i) Write-back (`cap_fast_apply_writeback`)**: at every `MIR_TERM_CALL` with `CAP_PLACE_WB_DST`, before argument moves clear slots and before returned-view root collection, collects the capabilities of every other `CAP_PLACE_WB_SRC` argument/callee via `cap_fast_push_root` and weak-adds them (with `CAP_VK_RETURNED`) to each destination's target base local (preferring direct `MIR_VIEW_MUT` targets over transitively carried ones so `Vec<mut_view<T>>` does not write back into previously stored elements; falling back to the parameter local itself when the destination is a `mut_view<C>` parameter with no local `Ref`), checking `cap_store_outlives` and widening on overflow per A2.
   - **(ii) Transitivity (`cap_fast_visit_stmt`, `cap_fast_push_root`)**: at every non-deref `MIR_RVALUE_REF` of a local `L` that holds active capabilities, carries `L`'s held capabilities (with `CAP_VK_RETURNED`, preserving `READ` vs `MUT`) onto the created view/mut_view local and checks `cap_store_outlives`, so results rooted in `L` (e.g. `vec_pop(mut_view(v))`) keep `L`'s owners borrowed even after `L`'s own last use.
   - **Candidate seeding & liveness**: seeded `can_cap` (in both `own_cap_check_impl` and `capf_mark_candidates`) with `MIR_BORROW_MUT` `Ref` base locals and `CAP_PLACE_WB_DST` locals when a body contains a write-back call; kept `cap_is_inline_call_arg_closure` from skipping closures marked `CAP_PLACE_WB_SRC`; ignored `MIR_STMT_DROP`/`MIR_TERM_DROP` marked `CAP_PLACE_DROP_CONTAINER` in `cap_stmt_effect`, `cap_term_uses`, `capf_stmt_backward`, and `capf_term_backward`.

3. **Unblock test-ordering updates (`tests/std/tensor_matrix/`, per `_workspaces/reports/unblock-T514n.md`)**:
   - ADR-0059 A4 is kept unchanged (0 rejections in `compiler/` and `std/`). Updated the 2 affected test sites while preserving every assertion:
     - `tests/std/tensor_matrix/soa_bundles.ax`: moved `aos_in` declaration before `d3` so `d3` does not outlive `aos_in` when `soa3_from_aos_f32(view(aos_in), mut_view(d3))` stores `view(aos_in)`'s capability into `d3`.
     - `tests/std/tensor_matrix/tensor_views.ax`: moved `assert(!tt.reshape_into_1d(mut_view(flat), [6usize]))` right before `cube` is created so `mut_view(flat)` does not conflict with `cube` holding `flat`'s capability.

## Files changed
- compiler/own/cap.ax
- compiler/own/init.ax
- tests/run/cap_store_via_mut_view/vec_of_views_ok.ax
- tests/std/tensor_matrix/soa_bundles.ax
- tests/std/tensor_matrix/tensor_views.ax
- tests/ui/cap_store_via_mut_view/closure_callee_put_outlives.ax
- tests/ui/cap_store_via_mut_view/closure_vec_pop_transitivity_outlives.ax
- tests/ui/cap_store_via_mut_view/closure_vec_push_outlives.ax
- tests/ui/cap_store_via_mut_view/fn_value_put_outlives.ax
- tests/ui/cap_store_via_mut_view/method_receiver_set_outlives.ax
- tests/ui/cap_store_via_mut_view/param_mut_view_leak_outlives.ax
- tests/ui/cap_store_via_mut_view/user_fn_put_outlives.ax
- tests/ui/cap_store_via_mut_view/valid_store_via_mut_view_ok.ax
- tests/ui/cap_store_via_mut_view/vec_pop_owner_write_conflict.ax
- tests/ui/cap_store_via_mut_view/vec_pop_transitivity_outlives.ax
- tests/ui/cap_store_via_mut_view/vec_push_outlives_owner.ax
- tests/ui/cap_store_via_mut_view/vec_push_owner_write_conflict.ax

## Tests

### Pre-fix reproduction (HEAD base compiler `_workspaces/artifacts/compiler-cache/axiomc2_O1_dd065b3443a9c0c8.exe`):
`python tools/axtest.py --compiler "..\_workspaces\artifacts\compiler-cache\axiomc2_O1_dd065b3443a9c0c8.exe" --filter ui/cap_store_via_mut_view --no-cache --verbose`
- `TOTAL 12 PASS 1 FAIL 11 SKIP 0 XFAIL 0` — all 11 negative compile-fail tests failed with `missing diagnostics`; `valid_store_via_mut_view_ok.ax` passed.

### Post-fix & post-unblock build & verification (in `build-snap-T514n/`):
1. `python tools/build_axiomc.py --out build --stage 3` (rebuilt against post-`T514e` HEAD):
   - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 376fc2cca054adb2b617a16db98bfcb70ab7979e901f3fed65723b73d9364394`
   - `STAGE0-GUARD OK` (6 smoke programs incl. `Xin chào thế giới`)
2. `python tools/axtest.py --compiler build/axiomc.exe --filter std/tensor_matrix --no-cache --verbose`:
   - `TOTAL 16 PASS 16 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`: `soa_bundles.ax` and `tensor_views.ax` pass in `interp`, `native`, `native-O1`).
3. `python tools/axtest.py --compiler build/axiomc.exe --filter cap_store_via_mut_view --no-cache --verbose`:
   - `TOTAL 15 PASS 15 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`: all 12 UI tests + `vec_of_views_ok.ax` in `interp`, `native`, `native-O1`).
4. `python tools/axtest.py --compiler build/axiomc.exe --exclude-requires axiom0-internal --filter ui/cap --filter run/cap --filter ui/own --filter run/own --filter ui/closure --filter run/closure --filter ui/slice --filter run/slice --filter perf/own_scaling --filter selfhost/own --filter selfhost/cap -j 2`:
   - `TOTAL 552 PASS 552 FAIL 0 SKIP 0 XFAIL 0`
5. `python tools/axtest.py --compiler build/axiomc.exe --exclude-requires axiom0-internal --smoke --baseline _workspaces/baseline-failures.txt -j 2`:
   - `BASELINE OK`, `TOTAL 56 PASS 56 FAIL 0 SKIP 0 XFAIL 0`
6. `python tools/archcheck.py`: `271 files scanned, 0 violations`
7. `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`
8. `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T514n`: verified 17 changed files cleanly staged (0 `REFUSED`).

## Spec deviations
none

## Follow-ups
- Add `tests/ui/cap_store_via_mut_view` and `tests/run/cap_store_via_mut_view` to `tools/affected_map.txt` (not in T514n's `paths`/`locks`).

STATUS: COMPLETE round=0
