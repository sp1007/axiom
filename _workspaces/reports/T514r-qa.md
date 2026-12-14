# T514r QA Gate

## Round 0

### Scope & change hygiene
- Report `_workspaces/reports/T514r-report.md` ends with `STATUS: COMPLETE round=0`.
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T514r`: exit 0, 0 `REFUSED` lines (stages report, QA report, `compiler/own/init.ax`, `tests/conformance/stress/e003.ax`, 3 engineer tests, and 4 QA adversarial tests; no generated bundles staged).
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK` (exit 0; `bootstrap/axiom0` untouched).
- Diff review of `compiler/own/init.ax` and `tests/conformance/stress/e003.ax`:
  - `rv_type_has_mut_view_container` (`TY_CLOSURE` branch) requires both a captured `mut_view<C>` destination (`has_cap_dst`) and a signature capable of transferring a view into it (parameter satisfying `rv_type_has_view_ext(..., false, true, ...)` or `rv_type_has_param`, or return type satisfying `rv_type_has_mut_view_container` or `rv_type_has_param`).
  - `rv_type_has_view_ext` for `TY_CLOSURE` is unchanged, preserving `CAP_PLACE_WB_SRC` for closures capturing views (including 0-arg closures returning scalars).
  - `mut_view<TY_CLOSURE>` remains `CAP_PLACE_WB_DST` via the `TY_MUT_VIEW` branch (`rv_type_has_view_ext`).
  - `tests/conformance/stress/e003.ax` properly declares `let mut b = Buffer { x: 1 };` and places `read(v);` after `mutate(mut_view(b)); //~ ERROR AX_CAP_CONFLICT_MUT` so `v` is live across the conflicting mutable borrow under `SPEC-11 AXS-CAP-009`.

### Concrete verification (in `build-snap-T514r/`, `--compiler build/axiomc2.exe`, `11427840` bytes)
1. **All 3 previously failing `fullrun-11` IDs + 3 new T514r tests (`--no-cache -v`)**:
   - Command: `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --no-cache -j 2 -v conformance/stress/e003.ax run/concurrency/disjoint/disjoint_struct_fields_and_slices.ax link/dll/gnu_ld_run.test ui/cap_store_via_mut_view/ho_closure_param_view_outlives.ax ui/cap_store_via_mut_view/ho_closure_ret_mut_view_outlives.ax run/cap_store_via_mut_view/ho_zero_arg_disjoint_slices_ok.ax`
   - Result: `TOTAL 10 PASS 10 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`:
     - `conformance/stress/e003.ax`: PASS
     - `link/dll/gnu_ld_run.test`: PASS
     - `run/concurrency/disjoint/disjoint_struct_fields_and_slices.ax` (`interp`, `native`, `native-O1`): PASS
     - `run/cap_store_via_mut_view/ho_zero_arg_disjoint_slices_ok.ax` (`interp`, `native`, `native-O1`): PASS
     - `ui/cap_store_via_mut_view/ho_closure_param_view_outlives.ax`: PASS
     - `ui/cap_store_via_mut_view/ho_closure_ret_mut_view_outlives.ax`: PASS
2. **Native-evidence spot-proof (step 4a)**:
   - Mutated `// stdout: sum=38\n` -> `// stdout: sum=39\n` in `build-snap-T514r/tests/run/cap_store_via_mut_view/ho_zero_arg_disjoint_slices_ok.ax` only and ran `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --no-cache -v run/cap_store_via_mut_view/ho_zero_arg_disjoint_slices_ok.ax`.
   - Result: `TOTAL 3 PASS 0 FAIL 3` (`interp`, `native`, `native-O1` all failed at byte 5: expected `sum=39\n`, actual `sum=38\n`, exit 1); restored and snapshot refreshed.
3. **Adversarial ADR-0059 A4 soundness checks (4 new UI tests added)**:
   - `tests/ui/cap_store_via_mut_view/qa_t514r_ho_closure_struct_view_param_outlives.ax`: closure capturing `mut_view(h)` taking a struct wrapper `Wrap { v: view<u32> }` passed to higher-order `apply` -> reports `AX_CAP_OUTLIVES_OWNER` (PASS).
   - `tests/ui/cap_store_via_mut_view/qa_t514r_ho_closure_tuple_mut_view_ret_outlives.ax`: 0-arg closure capturing `mut_view(h)` returning `(i32, mut_view<Holder>)` passed to higher-order `apply_tuple` -> reports `AX_CAP_OUTLIVES_OWNER` (PASS).
   - `tests/ui/cap_store_via_mut_view/qa_t514r_zero_arg_mut_view_closure_wb_src_outlives.ax`: 0-arg `|| -> i32` closure capturing `let mut` `mut_view<[i32]>` sub-slice (not `CAP_PLACE_WB_DST`) pushed into outer `Vec` via `vec_push(mut_view(v), f)` -> remains `CAP_PLACE_WB_SRC` and reports `AX_CAP_OUTLIVES_OWNER` (PASS).
   - `tests/ui/cap_store_via_mut_view/qa_t514r_ho_closure_generic_param_outlives.ax`: closure capturing `mut_view(h)` taking a generic struct instantiated with a view (`Boxed<view<u32>>`) passed to generic `apply<F, X>` -> reports `AX_CAP_OUTLIVES_OWNER` (PASS). Also verified monomorphized generic body `store_via_ho<T>` under `axiomc2 run --interp` reports `AX_CAP_OUTLIVES_OWNER` when `T = view<u32>`.

### taskgate T514r (`tools/taskgate.py`)
- Command (inside `build-snap-T514r/`):
  `python tools/taskgate.py --task T514r --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --cache-dir ../_workspaces/artifacts/axtest-cache --json-out ../_workspaces/artifacts/taskgate-T514r.json --extra conformance/stress/e003.ax run/concurrency/disjoint/disjoint_struct_fields_and_slices.ax link/dll/gnu_ld_run.test`
- root `D:/projects/compiler/new lang/build-snap-T514r`, HEAD `08289c99fb7b`, compiler `D:/projects/compiler/new lang/build-snap-T514r/build/axiomc2.exe`, `-j 2`
- planned: 242 ids (own 27, affected 188, smoke 35; deduplicated), 9 under `selfhost/`; wall time: 256.5 s (axtest 214.4 s)

| part | ids | results | PASS | FAIL | SKIP | XFAIL | CACHED |
|---|---|---|---|---|---|---|---|
| own | 27 | 33 | 33 | 0 | 0 | 0 | 0 |
| affected | 188 | 256 | 256 | 0 | 0 | 0 | 0 |
| smoke | 35 | 58 | 58 | 0 | 0 | 0 | 0 |
| **total (dedup)** | 242 | 337 | 337 | 0 | 0 | 0 | 0 |

- Unmatched changed files: none
- Deferred to periodic full run (8 ids): `selfhost/driver/qa_driver_full_interp.ax`, `selfhost/driver/qa_driver_full_native.ax`, `selfhost/interp_opt/qa_interp_opt_interp.ax`, `selfhost/interp_opt/qa_interp_opt_native.ax`, `selfhost/obj_link_driver/qa_obj_link_driver_diff.ax`, `selfhost/obj_link_driver/qa_obj_link_driver_smoke.ax`, `selfhost/own_mir_verify/qa_own_mir_diff_interp.ax`, `selfhost/own_mir_verify/qa_own_mir_diff_native.ax`
- Cache: `CACHED 0, miss 209, uncacheable 33, stored 195, dep_source exact, mismatch none`
- `WEAK-NATIVE`: 31 in the run; 0 in the task's own/changed tests
- Baseline: `BASELINE OK`, Failing ids: none
- `archcheck`: clean (exit 0), `272 files scanned, 0 violations`
- `smoke-check (tests/smoke.list)`: OK
- `axtest`: `TOTAL 337 PASS 337 FAIL 0 SKIP 0 XFAIL 0` (exit 0)
- `TASKGATE T514r exit=0`

### Findings
none

## Files changed
- tests/ui/cap_store_via_mut_view/qa_t514r_ho_closure_generic_param_outlives.ax
- tests/ui/cap_store_via_mut_view/qa_t514r_ho_closure_struct_view_param_outlives.ax
- tests/ui/cap_store_via_mut_view/qa_t514r_ho_closure_tuple_mut_view_ret_outlives.ax
- tests/ui/cap_store_via_mut_view/qa_t514r_zero_arg_mut_view_closure_wb_src_outlives.ax

VERDICT: PASS round=0
