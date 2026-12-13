# T514o QA

## Round 0

### Gate checks & evidence
1. **Change-set & freeze checks (repo root):**
   - `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T514o`: 0 `REFUSED` lines; 17 files staged (`_workspaces/reports/T514o-qa.md`, `_workspaces/reports/T514o-report.md`, `compiler/own/cap.ax`, 6 tests in `tests/run/cap_loop_closure/`, 8 tests in `tests/ui/cap_loop_closure/`).
   - `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`.
   - `python .claude/skills/axiom-tasks/scripts/taskctl.py snapshot T514o`: refreshed `build-snap-T514o` at HEAD `507b121` + 17 changed files; bundles regenerated (`47 generator(s), 163 file(s), 34.4s`).
2. **Fixed-point build (inside `build-snap-T514o`):**
   - `python tools/build_axiomc.py --root . --out build --stage 3`:
     `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 4d0f433282934a9c17fed361100e526b6bd9a20e91005fcaece778286d0bf884` (`BUILD-AXIOMC OK`).
3. **Own + adversarial tests fresh (`--no-cache`, inside `build-snap-T514o`):**
   - `python tools/axtest.py --compiler build/axiomc2.exe --filter cap_loop_closure --exclude-requires axiom0-internal --no-cache -j 2`:
     `TOTAL 26 PASS 26 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`.
4. **Native-evidence mutation spot-proof (inside `build-snap-T514o` only):**
   - Mutated `tests/run/cap_loop_closure/while_mut_closure_then_view.ax` (`exit: 63` -> `exit: 64`) and ran `python tools/axtest.py --compiler build/axiomc2.exe --filter while_mut_closure_then_view --exclude-requires axiom0-internal --no-cache -j 2`:
     - `FAIL run/cap_loop_closure/while_mut_closure_then_view.ax [interp]: exit code 63, expected 64`
     - `FAIL run/cap_loop_closure/while_mut_closure_then_view.ax [native]: exit code 63, expected 64`
     - `FAIL run/cap_loop_closure/while_mut_closure_then_view.ax [native-O1]: exit code 63, expected 64`
     - `TOTAL 3 PASS 0 FAIL 3` (exit 1); file immediately restored.
5. **Additional acceptance groups (`perf/own_scaling`, `selfhost/own_mir_verify/`, inside `build-snap-T514o`):**
   - `python tools/axtest.py --compiler build/axiomc2.exe --cache-dir ../_workspaces/artifacts/axtest-cache --filter perf/own_scaling --filter selfhost/own_mir_verify/ --exclude-requires axiom0-internal -j 2`:
     `TOTAL 19 PASS 19 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`.
6. **Full `taskgate.py` (inside `build-snap-T514o`):**
   - Command: `python tools/taskgate.py --task T514o --compiler build/axiomc2.exe --build-dir build --cache-dir ../_workspaces/artifacts/axtest-cache --exclude-requires axiom0-internal -j 2 --json-out _workspaces/artifacts/taskgate-T514o.json`
   - `planned: 234 ids (own 14, affected 198, smoke 36; deduplicated), 13 under selfhost/; wall time: 123.7 s`
   - `| own | 14 | 26 | PASS 26 | FAIL 0 |`
   - `| affected | 198 | 276 | PASS 276 | FAIL 0 |`
   - `| smoke | 36 | 55 | PASS 55 | FAIL 0 |`
   - `| total (dedup) | 234 | 331 | PASS 331 | FAIL 0 | SKIP 0 | XFAIL 0 | CACHED 209 |`
   - `Cache: CACHED 209, miss 25, uncacheable 38, stored 25, dep_source exact, verification sample seed=1681554330 n=20 of 171 hits, mismatch none`
   - `WEAK-NATIVE: 31 in the run; 0 in the task's own/changed tests`
   - `Baseline: BASELINE OK`, `Failing ids: none`
   - `archcheck: clean (exit 0) archcheck: 271 files scanned, 0 violations`
   - `smoke-check (tests/smoke.list): OK; est. worst-case draw 26 s`
   - `TASKGATE T514o exit=0`

### Adversarial audit (`compiler/own/cap.ax`)
- **Back-edge pruning (`cap_fast_filter_back_edge`):** Filters slots on CFG back edges (`rpo_pos[tgt] <= rpo_k`) using `cap_holder_is_live_strict(src_bits, src_caps, fctx, body, tgt_v, 0, holder_v, 0)` while reading from `src_bits` (so transitive reborrow children in `src_bits` remain visible during filtering). Forward edges are unfiltered, preserving straight-line unused-user-local conflict detection (`has_use == 0`, `MIR_LOCAL_USER`).
- **Transitive reborrow liveness (`cap_holder_is_live_strict`):** Queries `own_cap_live_at` and recursively follows active reborrow slots (`(*ci).place.local.v == holder_v`) up to depth 16; also used in `cap_fast_check_invalidate`. Verified with `qagate_reborrow_chain_across_loop_conflict.ax` (outer `m = mut_view(x)`, `p = view(*m)` where `m` is unused in/after the loop and `p` is used in the loop -> `AX_CAP_CONFLICT_READ` preserved) and `qagate_loop_continue_and_reborrow_dead.ax` (dead 2-level reborrow + `continue` back edge -> accepted and runs to exact exit 46).
- **`width == 1` merge widening (`cap_fast_merge`):** For bits active in both `src` and `dst` (`sw & dw`), merges `view_kind` when `cap_place_same` holds and sets `fctx.overflowed = true` when places differ so `own_cap_check_impl` widens and retains both capabilities. Verified with `qagate_conditional_outer_view_post_loop_conflict.ax` (`keep = view(y)` before loop, conditionally `keep = view(x)` after `g()` in loop, read only after loop -> `AX_CAP_CONFLICT_MUT` preserved).
- **Post-loop closure liveness:** Verified with `qagate_outer_closure_used_post_loop_conflict.ax` (closure declared before loop, called only after loop -> `AX_CAP_CONFLICT_READ` preserved on `view(x)` inside loop).
- **Owner-access pass (`thir != 0`, `acc != 0`):** `facts` is initialized from `(*acc).facts` (non-null); `cap_fast_visit_bb` / `cap_fast_visit_stmt` suppress `cap_fast_check_conflict` when `acc != 0`, so `has_use == null` is never dereferenced. `cap_build_has_use` matches `cap_stmt_effect` / `cap_term_uses`.

### Findings
None.

### Notes / Follow-ups
- Non-blocking note: `cap_holder_is_live_strict` returns `false` when `depth >= 16`; returning `true` would be conservatively sound for synthetic >16-deep reborrow chains (not a practical issue at 16 levels).

## Files changed
- tests/ui/cap_loop_closure/qagate_conditional_outer_view_post_loop_conflict.ax
- tests/ui/cap_loop_closure/qagate_reborrow_chain_across_loop_conflict.ax
- tests/ui/cap_loop_closure/qagate_outer_closure_used_post_loop_conflict.ax
- tests/run/cap_loop_closure/qagate_loop_continue_and_reborrow_dead.ax

VERDICT: PASS round=0
