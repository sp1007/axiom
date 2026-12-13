# T514n QA Report

## Round 0

### 1. Gate Hygiene & Change Scope
- Report status: `_workspaces/reports/T514n-report.md` ends with `STATUS: COMPLETE round=0`.
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T514n`: **exit 0**, 23 staged files (17 implementation/test files + 2 reports + 4 QA adversarial tests added below), **0 `REFUSED`**.
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: **`HARNESS OK`** (exit 0; axiom0 freeze intact, board valid).
- `python .claude/skills/axiom-tasks/scripts/taskctl.py snapshot T514n`: refreshed cleanly at `HEAD 526bed6 + 23 changed, 0 deleted file(s) of T514n`; `bundles regenerated in build-snap-T514n: 47 generator(s), 163 file(s), 40.8s`.
- `python tools/archcheck.py` (via `taskgate.py` in snapshot): `271 files scanned, 0 violations` (exit 0).

### 2. Fixed-Point Build Verification (in `build-snap-T514n/`)
- Command: `python tools/build_axiomc.py --out build --stage 3`
- Result: `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 376fc2cca054adb2b617a16db98bfcb70ab7979e901f3fed65723b73d9364394 (11253760 bytes)` (exit 0).

### 3. Specification, Implementation & Unblock Audit
- **ADR-0059 A4 (i) Write-back (`compiler/own/init.ax`, `compiler/own/cap.ax`)**:
  - `rv_type_has_view_ext` checks `TY_VIEW`/`TY_MUT_VIEW`, `TY_ARRAY`/`TY_SLICE`, `TY_TUPLE`/`TY_STRUCT` (fields + generic `args`), `TY_ENUM` (variants + generic `args`), `TY_CLOSURE` (captured views/places), and single-hop `TY_PTR` (without recursing through cyclic pointers; bare raw pointers remain non-view under `own_type_has_view`).
  - `rv_type_has_mut_view_container` recognizes `mut_view<C>` with view-containing `C` across fn items, generic instances, method receivers (`self: mut_view<Self>`), function values, and closure callees (including closure environments capturing `mut_view<C>`).
  - `cap_fast_apply_writeback` runs before argument moves clear slots and before returned-view root collection, weak-adds all other `CAP_PLACE_WB_SRC` capabilities into the destination's target base local(s) (preferring direct `MIR_VIEW_MUT` targets over transitively carried ones, following `DEREF` chains via `cap_fast_wb_follow_and_apply`, and falling back to the parameter local itself when `dst_l` is a `mut_view<C>` parameter), checks `cap_store_outlives`, and widens per ADR-0059 A2 on slot overflow.
- **ADR-0059 A4 (ii) Transitivity (`compiler/own/cap.ax`)**:
  - `cap_fast_visit_stmt` carries active capabilities held by `L` onto `view(L)` / `mut_view(L)` / non-deref projections (preserving `READ` vs `MUT` with `CAP_VK_RETURNED`), so results rooted in `L` (e.g., `vec_pop(mut_view(v))`) keep `L`'s owners borrowed even after `L`'s last use.
- **Container-drop liveness (AXS-CAP-009)**:
  - `MIR_STMT_DROP` and `MIR_TERM_DROP` on view-containing containers are annotated with `CAP_PLACE_DROP_CONTAINER` and excluded from `cap_stmt_effect`, `cap_term_uses`, `capf_stmt_backward`, and `capf_term_backward`.
- **Closure captures pushed into containers**:
  - `cap_is_inline_call_arg_closure` preserves closures marked `CAP_PLACE_WB_SRC` (verified for both bound closures and inline closure literals).
- **Unblock test updates (`_workspaces/reports/unblock-T514n.md`)**:
  - `tests/std/tensor_matrix/soa_bundles.ax`: moved `let aos_in: [18]f32 = [...]` declaration above `dx`/`dy`/`dz`/`d3`; all original assertions preserved verbatim.
  - `tests/std/tensor_matrix/tensor_views.ax`: moved `assert(!tt.reshape_into_1d(mut_view(flat), [6usize]))` immediately before `let mut cube = ...` (`tt` and `flat` are unchanged across those lines); all original assertions preserved verbatim.

### 4. Native-Evidence Spot-Proof (Step 4a)
- Checked all touched/added run tests: `tests/run/cap_store_via_mut_view/vec_of_views_ok.ax` checks exact `stdout: len=3\nsum=42\nwrite=11\n` and `exit: 42` in `interp`, `native`, and `native-O1` (`WEAK-NATIVE 0`).
- Spot-proof in `build-snap-T514n/` (mutated `// exit: 42` → `// exit: 99`, ran `python tools/axtest.py --compiler build/axiomc2.exe --filter run/cap_store_via_mut_view/vec_of_views_ok --no-cache --verbose`, then restored):
  - `FAIL run/cap_store_via_mut_view/vec_of_views_ok.ax [interp]: exit code 42, expected 99`
  - `FAIL run/cap_store_via_mut_view/vec_of_views_ok.ax [native]: exit code 42, expected 99`
  - `FAIL run/cap_store_via_mut_view/vec_of_views_ok.ax [native-O1]: exit code 42, expected 99`
  - `TOTAL 3 PASS 0 FAIL 3 SKIP 0 XFAIL 0` (exit 1). Confirmed live native check.

### 5. Adversarial Tests Added (Boundary Cross-Checks)
Added 4 adversarial UI tests under `tests/ui/cap_store_via_mut_view/` (all verified failing cleanly with the expected diagnostic in the refreshed snapshot):
1. `qa_inline_closure_vec_push_outlives.ax`: inline closure literal `vec_push(mut_view(v), || -> u32 { s.x })` (`cap_is_inline_call_arg_closure` + `CAP_PLACE_WB_SRC` seam) → `AX_CAP_OUTLIVES_OWNER`.
2. `qa_nine_owners_widening_conflict.ax`: pushing 9 distinct owners' views into `Vec<view<u32>>` and mutating the 9th owner while `v` is live (ADR-0059 A2 widening under A4 write-back) → `AX_CAP_CONFLICT_MUT`.
3. `qa_mut_view_vec_pop_read_conflict.ax`: pushing `mut_view(s.x)` into `Vec<mut_view<u32>>`, popping `r = vec_pop(mut_view(v))`, and reading `s.x` after `v`'s last use (A4 write-back + transitivity preserving `MIR_VIEW_MUT` + D3 owner READ) → `AX_CAP_CONFLICT_READ`.
4. `qa_closure_capture_mut_view_dst_outlives.ax`: closure callee capturing `mut_view(h)` storing `view(y)` of inner owner (`func_wb_dst` seam) → `AX_CAP_OUTLIVES_OWNER`.
(Also probed reborrow `put(mut_view(*m), view(y))` and two `mut_view<Holder>` destinations `transfer(mut_view(a), mut_view(b))` in scratch: both rejected with `AX_CAP_OUTLIVES_OWNER`.)

### 6. Taskgate & Full Acceptance Suite Results (in `build-snap-T514n/`)

#### `taskgate.py`
Command: `python tools/taskgate.py --task T514n --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal --cache-dir ../_workspaces/artifacts/axtest-cache -j 2 --json-out _workspaces/artifacts/taskgate-T514n.json`

- Planned: `239 ids (own 19, affected 203, smoke 36; deduplicated), 13 under selfhost/`
- Unmatched changed files: `none`
- Deferred to periodic full run: 15 heavy selfhost ids (`selfhost/backend`, `driver`, `interp`, `interp_opt`, `obj_link_driver`, `opt`, `own_mir_verify`, `verify` — their `bundles_current.test` and `selfhost/own/qa_own_init.ax`, `selfhost/cap/qa_own_cap.ax` ran and passed)
- Smoke: `seed=1382364735`, always `run/str/hello.ax`, `ui/typeck/type_unknown.ax`, `diff/002-arithmetic.ax` + 33 group picks
- Cache: `CACHED 0, miss 188, uncacheable 39, stored 176, dep_source exact, verification sample seed=1740561780 n=12 of 12 hits, mismatch none, rejected {}, producer snapshot`
- WEAK-NATIVE: `31 in the run; 0 in the task's own/changed tests`
- Baseline: `BASELINE OK`, Failing ids: `none`
- archcheck: `271 files scanned, 0 violations` (exit 0)
- smoke-check (`tests/smoke.list`): `OK; est. worst-case draw 28 s`
- axtest: `TOTAL 332 PASS 332 FAIL 0 SKIP 0 XFAIL 0` (exit 0)
- `TASKGATE T514n exit=0`

#### Remaining Acceptance Groups (`ui/slice`, `run/slice`, `perf/own_scaling`, `tests/std`)
Command: `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --cache-dir ../_workspaces/artifacts/axtest-cache --filter ui/slice --filter run/slice --filter perf/own_scaling --filter std --baseline _workspaces/baseline-failures.txt -j 2`
- `BASELINE OK`
- `TOTAL 1055 PASS 1055 FAIL 0 SKIP 0 XFAIL 0` (exit 0)

### Findings
None.

## Files changed
- tests/ui/cap_store_via_mut_view/qa_closure_capture_mut_view_dst_outlives.ax
- tests/ui/cap_store_via_mut_view/qa_inline_closure_vec_push_outlives.ax
- tests/ui/cap_store_via_mut_view/qa_mut_view_vec_pop_read_conflict.ax
- tests/ui/cap_store_via_mut_view/qa_nine_owners_widening_conflict.ax

## Follow-ups
- Add `tests/ui/cap_store_via_mut_view` and `tests/run/cap_store_via_mut_view` to `tools/affected_map.txt` (noted in engineer report; outside T514n `paths`/`locks`).

VERDICT: PASS round=0
