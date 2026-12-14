# T514r report

## Summary
Resolved both root-cause regressions (3 failing test IDs) from `fullrun-11` (`_workspaces/reports/fullrun-11-triage.md`):

1. **Closure write-back destination precision (`compiler/own/init.ax`, `rv_type_has_mut_view_container`, `SPEC-11 AXS-CAP-010` / `ADR-0059 A4`)**:
   - Narrowed the `k == TY_CLOSURE` branch in `rv_type_has_mut_view_container`: after checking that a captured field contains a `mut_view<C>`, it now returns `true` only when the closure's call signature can actually transfer a view into that captured container — either some parameter in `(*ty).param_types` satisfies `rv_type_has_view_ext(thir, pty_v, false, true, depth + 1)` or `rv_type_has_param(thir, pty_v)`, or `(*ty).ret_type.v` satisfies `rv_type_has_mut_view_container(thir, ret_v, depth + 1)` or `rv_type_has_param(thir, ret_v)`.
   - Left `rv_type_has_view_ext` for `TY_CLOSURE` unchanged so closures capturing views remain `CAP_PLACE_WB_SRC` (e.g., `vec_push(mut_view(v), f)`).
   - Eliminates the false positive `AX_CAP_OUTLIVES_OWNER` on 0-arg `|| -> i32` closures capturing disjoint `let mut` `mut_view<[i32]>` sub-slices passed to `par_join` in `tests/run/concurrency/disjoint/disjoint_struct_fields_and_slices.ax` and the cascading failure in `tests/link/dll/gnu_ld_run.test`, while preserving ADR-0059 A4 soundness for view-accepting and `mut_view<C>`-returning closures.

2. **Stale pre-NLL test (`tests/conformance/stress/e003.ax`, `SPEC-11 AXS-CAP-009`)**:
   - Updated `let b = Buffer { x: 1 };` to `let mut b = Buffer { x: 1 };` and moved `read(v);` after `mutate(mut_view(b)); //~ ERROR AX_CAP_CONFLICT_MUT` so `v` is live across the conflicting `mut_view(b)` borrow under `AXS-CAP-009`.

3. **Regression tests**:
   - Added `tests/ui/cap_store_via_mut_view/ho_closure_param_view_outlives.ax`: higher-order `apply(f, view(y))` where `f` captures `mut_view(h)` and takes `x: view<u32>` still reports `AX_CAP_OUTLIVES_OWNER`.
   - Added `tests/ui/cap_store_via_mut_view/ho_closure_ret_mut_view_outlives.ax`: higher-order `apply_ret(f, view(y))` where 0-arg `f` captures `mut_view(h)` and returns `mut_view<Holder>` still reports `AX_CAP_OUTLIVES_OWNER`.
   - Added `tests/run/cap_store_via_mut_view/ho_zero_arg_disjoint_slices_ok.ax`: positive run test exercising two 0-arg closures capturing disjoint `let mut` `mut_view<[i32]>` sub-slices passed to a higher-order `join` function (`stdout: sum=38\n`).

## Files changed
- compiler/own/init.ax
- tests/conformance/stress/e003.ax
- tests/ui/cap_store_via_mut_view/ho_closure_param_view_outlives.ax
- tests/ui/cap_store_via_mut_view/ho_closure_ret_mut_view_outlives.ax
- tests/run/cap_store_via_mut_view/ho_zero_arg_disjoint_slices_ok.ax

## Tests
All builds and tests were run in the clean snapshot `build-snap-T514r/` with `--compiler build/axiomc2.exe`:

- `python tools/build_axiomc.py --out build --stage 3`:
  - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 9c4ea864d6e7d8f03e18288c350fd30e96994ab720fa68e4e9bd7099702c0804 (11427840 bytes)`
  - `STAGE0-GUARD OK: axiomc1 and B produced byte-identical .exe on 6 smoke program(s) (O1, incl. Xin chào thế giới)`
- `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --no-cache -v conformance/stress/e003.ax run/concurrency/disjoint/disjoint_struct_fields_and_slices.ax ui/cap_store_via_mut_view run/cap_store_via_mut_view`:
  - `e003.ax`: PASS (`1/1`)
  - `disjoint_struct_fields_and_slices.ax`: PASS all 3 legs (`interp`, `native`, `native-O1`, `WEAK-NATIVE 0`)
  - `ho_zero_arg_disjoint_slices_ok.ax`: PASS all 3 legs (`interp`, `native`, `native-O1`, `WEAK-NATIVE 0`)
  - `ho_closure_param_view_outlives.ax`: PASS
  - `ho_closure_ret_mut_view_outlives.ax` (after fixing `FnOnce<mut_view<Holder>>` bound): PASS (`TOTAL 1 PASS 1 FAIL 0`)
- `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --no-cache ui/cap ui/cap_loop_closure ui/cap_owner_access ui/cap_proj_dest_aggregate ui/cap_return_view ui/cap_return_view_closure ui/cap_return_view_generic ui/cap_store_via_mut_view run/cap run/cap_loop_closure run/cap_owner_access run/cap_proj_dest_aggregate run/cap_return_view run/cap_return_view_closure run/cap_return_view_generic run/cap_store_via_mut_view conformance/stress selfhost/own selfhost/cap`:
  - `TOTAL 254 PASS 254 FAIL 0 SKIP 0 XFAIL 0`
- `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --no-cache --smoke`:
  - `TOTAL 57 PASS 57 FAIL 0 SKIP 0 XFAIL 0`
- `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --no-cache -v link/dll/gnu_ld_run.test`:
  - `TOTAL 1 PASS 1 FAIL 0 SKIP 0 XFAIL 0`
- `python tools/archcheck.py`: `272 files scanned, 0 violations` (exit 0)
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK` (exit 0)
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T514r`: exit 0 (5 changed files + report)

## Spec deviations
none

## Follow-ups
none

STATUS: COMPLETE round=0
