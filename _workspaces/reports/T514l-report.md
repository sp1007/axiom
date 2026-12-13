# T514l report

## Summary
Closed the two capability-analysis soundness gaps from T514f QA follow-ups 1–2 per SPEC-11 AXS-CAP-010 ("Projected destinations and multi-view aggregates") and ADR-0059 amendment A3 (with widening per A2):

1. **Projected destinations (`compiler/own/init.ax`, `compiler/own/cap.ax`)**:
   - Removed the `destination.proj_count == 0` guard in `own_mark_returned_view_calls` (`init.ax`), `cap_call_root_local_at` (`cap.ax`), and the call/statement destination handlers in `cap_fast_visit_bb`, `cap_fast_visit_stmt`, `own_cap_check_impl`, and `capf_mark_candidates`.
   - Updated `rv_operand_type`, `rv_term_callee_root_vk`, and `rv_term_call_roots` (`init.ax`) to use `own_place_type` so calls through projected function values into projected destinations (`h.v = (ops.f)(..)`) and projected root arguments are handled uniformly across rules 1, 2, and 3.
   - Added `cap_fast_weak_add` (`cap.ax`) so writing a `Ref`, `Use`, `Aggregate`, or returned-view `Call` result into a projected destination performs a weak update on the destination's base local (keeping existing capabilities and adding the new ones, checking `cap_store_outlives` on the newly added capabilities, deduplicating by place via `cap_place_same`, merging view kinds via `cap_merge_vk` with exclusive `MIR_VIEW_MUT` winning, and setting `fctx.overflowed = true` on overflow so `own_cap_check_impl` widens and retries).
   - Updated `cap_fast_merge` so multi-slot runs (`width > 1`) perform set-union per local via `cap_fast_weak_add` while `width == 1` keeps the original bit-level merge with zero extra cost.

2. **Multi-view aggregates and projected view reads (`compiler/own/init.ax`, `compiler/own/cap.ax`)**:
   - Reworked `MIR_RVALUE_AGGREGATE` in `cap_fast_visit_stmt` to collect the union of every operand's capabilities in `fctx.scratch` via `capa_push_cap` (deduplicating by place via `cap_place_same`, never dropping roots: overflow sets `fctx.overflowed = true` and widens up to `ref_count`).
   - Counted multi-view aggregates (aggregates with >= 2 operands in `can_cap`) toward `multi_roots` after `can_cap` BFS so bodies with neither multi-root calls nor multi-view aggregates remain at `width = 1`.
   - In `own_mark_returned_view_calls`, annotated non-deref projected operands in `USE` and `AGGREGATE` statements whose projected type contains a view (`own_type_has_view`), so projecting a view out of a multi-view aggregate (`let v = t.0`) propagates all of `t`'s capabilities without falsely propagating capabilities into non-view fields (`let n = t.1`).
   - Replaced pointer-based `projs` deduplication in `cap_fast_push_root` and `capa_push_cap` with place-based `cap_place_same` (`own_region_relate == MIR_REGION_SAME`).

3. **Affected map (`tools/affected_map.txt`)**:
   - Added `tests/ui/cap_proj_dest_aggregate` and `tests/run/cap_proj_dest_aggregate` to the `compiler/own` row.

4. **Compiler / stdlib self-check**:
   - Stage-3 self-host bootstrap (`axiom0 -> axiomc1 -> axiomc2 == axiomc3`) passed with 0 `compiler/` or `std/` sources rejected by the stricter rule.

## Files changed
- compiler/own/cap.ax
- compiler/own/init.ax
- tests/run/cap_proj_dest_aggregate/proj_dest_and_aggregates_ok.ax
- tests/run/closure/qa_mixed_captures.ax
- tests/ui/cap_proj_dest_aggregate/aggregate_nine_views_outlives.ax
- tests/ui/cap_proj_dest_aggregate/array_two_views_outlives.ax
- tests/ui/cap_proj_dest_aggregate/proj_dest_fn_value_outlives.ax
- tests/ui/cap_proj_dest_aggregate/proj_dest_generic_pick_outlives.ax
- tests/ui/cap_proj_dest_aggregate/proj_dest_mut_conflict_read.ax
- tests/ui/cap_proj_dest_aggregate/proj_dest_nested_outlives.ax
- tests/ui/cap_proj_dest_aggregate/proj_dest_rule1_outlives.ax
- tests/ui/cap_proj_dest_aggregate/proj_field_write_aggregate_outlives.ax
- tests/ui/cap_proj_dest_aggregate/struct_two_views_outlives.ax
- tests/ui/cap_proj_dest_aggregate/tuple_first_owner_outlives.ax
- tests/ui/cap_proj_dest_aggregate/tuple_id_first_owner_outlives.ax
- tests/ui/cap_proj_dest_aggregate/tuple_project_view_outlives.ax
- tools/affected_map.txt

## Tests

### Pre-fix reproduction (baseline HEAD compiler `build-snap-T514l/build/axiomc.exe`, sha256 `8364398bf6561d71`):
`python tools/axtest.py --compiler build-snap-T514l/build/axiomc.exe --filter ui/cap_proj_dest_aggregate --no-cache --verbose`
- `TOTAL 12 PASS 0 FAIL 12 SKIP 0 XFAIL 0` — all 12 compile-fail tests failed with `missing diagnostics` (accepted by the pre-fix compiler).

### Post-fix build & verification (in `build-snap-T514l/`):
1. `python tools/build_axiomc.py --out build --stage 3`:
   - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 85d15d5c898f545e59de8f9d6bdce9b87eeb57b0bbdcb721c3e8bca696f514f4`
   - `STAGE0-GUARD OK`
2. `python tools/axtest.py --compiler build/axiomc.exe --filter cap_proj_dest_aggregate --no-cache --verbose`:
   - `TOTAL 15 PASS 15 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`: all 12 UI tests + `proj_dest_and_aggregates_ok.ax` in `interp`, `native`, `native-O1`).
3. `python tools/axtest.py --compiler build/axiomc.exe --exclude-requires axiom0-internal --filter ui/cap --filter run/cap --filter ui/closure --filter ui/own --filter run/own --filter verify/own --filter conformance/adversarial --filter selfhost/own --filter selfhost/cap`:
   - `TOTAL 349 PASS 349 FAIL 0 SKIP 0 XFAIL 0`
4. `python tools/axtest.py --compiler build/axiomc.exe --exclude-requires axiom0-internal --smoke --baseline _workspaces/baseline-failures.txt`:
   - `BASELINE OK`, `TOTAL 59 PASS 59 FAIL 0 SKIP 0 XFAIL 0`
5. `python tools/archcheck.py`: `270 files scanned, 0 violations`
6. `python tools/axtest_affected.py --check-map`: `MAP-CHECK OK`
7. `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`
8. `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T514l`: verified clean change set.

## Spec deviations
none

## Follow-ups
none (write-back through `mut_view` container arguments and transitivity are already tracked in T514n per ADR-0059 A4).

## Round 1 (after architect unblock)
Addressed QA Round 0 finding F1 per `_workspaces/reports/unblock-T514l.md` (commit `e1375bd8`):
- Updated `tests/run/closure/qa_mixed_captures.ax` to remove only the illegal intermediate direct read of `b` (`if b != 25 { return 2; }`) between the two calls to closure `c` (which holds `mut_view(b)` per SPEC-11 AXS-CAP-010/011 and ADR-0059 A3 + D3). Kept `r1 == 65`, `r2 == 70`, and the post-last-use check `b == 30` intact. Did not weaken AXS-CAP-010/011 or touch any compiler code or QA's 5 adversarial tests.
- Refreshed snapshot `build-snap-T514l/` to current HEAD `7ca056e` + T514l's 24 changed files and rebuilt stage 3.

### Round 1 verification (in `build-snap-T514l/`):
1. `python tools/build_axiomc.py --out build --stage 3`:
   - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 851b5b3ed68c2337717ec6bd1a260c427d26357eced29aad4319837644046696`
   - `STAGE0-GUARD OK`
2. `python tools/axtest.py --compiler build/axiomc.exe --filter run/closure/qa_mixed_captures.ax --no-cache --verbose`:
   - `TOTAL 3 PASS 3 FAIL 0 SKIP 0 XFAIL 0` (`[interp]`, `[native]`, `[native-O1]`)
3. `python tools/axtest.py --compiler build/axiomc.exe --exclude-requires axiom0-internal --filter run/closure --filter cap_proj_dest_aggregate --filter ui/cap --filter run/cap --no-cache`:
   - `TOTAL 278 PASS 278 FAIL 0 SKIP 0 XFAIL 0`
4. `python tools/axtest.py --compiler build/axiomc.exe --exclude-requires axiom0-internal --smoke --baseline _workspaces/baseline-failures.txt`:
   - `BASELINE OK`, `TOTAL 59 PASS 59 FAIL 0 SKIP 0 XFAIL 0`
5. `python tools/archcheck.py`: `271 files scanned, 0 violations`
6. `python tools/axtest_affected.py --check-map`: `MAP-CHECK OK`
7. `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T514l`: 0 `REFUSED` lines (24 files staged cleanly, merging QA's 5 adversarial tests from `T514l-qa.md`)
8. `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`

STATUS: COMPLETE round=1
