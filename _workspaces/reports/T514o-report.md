# T514o report

## Summary
Fixed capability liveness in `compiler/own/cap.ax` (SPEC-11 AXS-CAP-009, AXS-CAP-003, REQ-CAP-040, REQ-CAP-025, REQ-OPT-386) so that a capability held by a local — including a `mut_view`- or `view`-capturing closure declared in a loop body or in straight-line code — dies at its last use and does not carry across loop back edges into the next iteration's re-initialization.

### Root cause
1. **Liveness not checked for non-returned capabilities in `cap_fast_check_conflict`.** Previously, `cap_fast_check_conflict` only queried liveness (`cap_local_used_from`) when `(cv_raw & CAP_VK_RETURNED) != 0u8`. All direct views and closure captures were treated as permanently live until `StorageDead` (which the MIR builder does not emit for ordinary block-scoped locals), causing:
   - a `mut_view`-capturing closure in a loop body to conflict with a subsequent `view(x)` after its last call (`AX_CAP_CONFLICT_READ`), and to conflict with itself across the back edge (`AX_CAP_CONFLICT_MUT`);
   - straight-line `let rd = || ...; rd(); let mut wr = || ...; wr()` (T514m report note) and `inner() + bump(mut_view(s))` (`vp7.ax`, T514m QA) to fail with `AX_CAP_CONFLICT_MUT`.
2. **Pre-existing `width == 1` merge soundness gap in `cap_fast_merge`.** Found while verifying `outer_view_carried_across_iterations_conflict.ax`: when `fctx.width == 1`, `cap_fast_merge` only merged bits in `sw & (~dw)` and silently ignored bits already set in both `src` and `dst` (`sw & dw`), dropping a second distinct capability place (e.g. `keep` initialized to `view(y)` before a loop and reassigned to `view(x)` inside it) instead of merging `view_kind` or setting `fctx.overflowed = true` to widen.

### Fix (`compiler/own/cap.ax`)
- Built per-body `OwnCapFacts` (`capf_build`, already used by `own_cap_check_access` and the MIR oracle) and a linear-pass `has_use` table (`cap_build_has_use`) once in `own_cap_check_impl`, storing both in `FastCapCtx` so conflict and invalidation checks are $O(1)$ per block.
- Added `cap_holder_is_live_strict`: checks `own_cap_live_at(facts, body, bb_idx, stmt_idx, holder_v)` and transitively follows active reborrows in `bits` (bounded by depth 16) so reborrow chains (`let m = mut_view(a); let p = view(*m); ... *p`) keep the originating owner borrowed while `p` is live, even when `m` has no later syntactic use. Used in `cap_fast_check_invalidate` as well.
- Added `cap_holder_is_live_for_conflict`: returns true when `cap_holder_is_live_strict` is true; for non-returned capabilities held by a named user local (`MIR_LOCAL_USER`) with zero uses anywhere in the body (`has_use[l] == 0`), preserves straight-line AXS-CAP-003 conflict rejection (`let v1 = mut_view(a); let v2 = view(a);` in `test_view_cap.ax`, `test_view_qa.ax`, `capture_conflict_mut.ax`).
- Added `cap_fast_filter_back_edge` in `cap_fast_run`: on CFG back edges (`rpo_pos[tgt] <= rpo_k`), prunes capability slots whose holder is strictly dead at `(tgt, 0)` (`!cap_holder_is_live_strict`), ensuring loop-body locals (even unused ones) never leak across the back edge while outer closures/views that are actually used in later iterations remain live.
- Fixed `cap_fast_merge` at `fctx.width == 1`: for slots active in both `src` and `dst` (`sw & dw`), merges `view_kind` if `cap_place_same` holds, and sets `fctx.overflowed = true` when the places differ so `own_cap_check_impl` widens and retains both capabilities.

### Verdict changes
None among existing tests. All existing `tests/ui/cap*`, `tests/run/cap*`, `tests/ui/own`, `tests/run/own`, `tests/ui/closure`, `tests/run/closure`, `tests/ui/cap_return_view_closure` (including all `qagate_*`), `perf/own_scaling`, and selfhost `own` / `cap` / `own_mir_verify` tests pass unchanged.

## Files changed
- compiler/own/cap.ax
- tests/run/cap_loop_closure/while_mut_closure_then_view.ax
- tests/run/cap_loop_closure/for_mut_closure_then_view.ax
- tests/run/cap_loop_closure/nested_closure_in_loop.ax
- tests/run/cap_loop_closure/straight_line_read_then_write_closure.ax
- tests/run/cap_loop_closure/straight_line_mut_closure_then_mut_view.ax
- tests/ui/cap_loop_closure/view_while_loop_closure_live.ax
- tests/ui/cap_loop_closure/outer_closure_called_in_loop_conflict.ax
- tests/ui/cap_loop_closure/outer_view_carried_across_iterations_conflict.ax
- tests/ui/cap_loop_closure/nested_writing_closure_in_loop_live_conflict.ax
- tests/ui/cap_loop_closure/reborrow_chain_conflict_mut.ax

## Tests
All builds and tests ran in `build-snap-T514o` with `build/axiomc2.exe`, `--exclude-requires axiom0-internal`, `--no-cache`, `-j 2`:
- `python tools/build_axiomc.py --root . --out build --stage 3`: `FIXED-POINT (O1) OK` (seeded B==C, `sha256=4d0f433282934a9c17fed361100e526b6bd9a20e91005fcaece778286d0bf884`), `STAGE0-GUARD OK`, `BUILD-AXIOMC OK`.
- `axtest --filter cap_loop_closure`: TOTAL 20 PASS 20 FAIL 0, WEAK-NATIVE 0 (5 run tests × 3 modes interp/native/native-O1 + 5 ui tests).
- `axtest --filter ui/cap`: TOTAL 160 PASS 160 FAIL 0 (incl. `cap_return_view_closure` and all `qagate_*`).
- `axtest --filter run/cap`: TOTAL 60 PASS 60 FAIL 0, WEAK-NATIVE 0.
- `axtest --filter ui/own`: TOTAL 55 PASS 55 FAIL 0.
- `axtest --filter run/own`: TOTAL 54 PASS 54 FAIL 0.
- `axtest --filter ui/closure`: TOTAL 11 PASS 11 FAIL 0.
- `axtest --filter run/closure`: TOTAL 97 PASS 97 FAIL 0 (WEAK-NATIVE 18 pre-existing untouched).
- `axtest --filter perf/own_scaling`: TOTAL 13 PASS 13 FAIL 0.
- `axtest --filter selfhost/own/`: TOTAL 4 PASS 4 FAIL 0.
- `axtest --filter selfhost/cap/`: TOTAL 4 PASS 4 FAIL 0.
- `axtest --filter selfhost/own_mir_verify/`: TOTAL 6 PASS 6 FAIL 0.
- `axtest --smoke`: TOTAL 59 PASS 59 FAIL 0, WEAK-NATIVE 0.
- `python tools/archcheck.py`: 271 files scanned, 0 violations.
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`.

## Spec deviations
none

## Follow-ups
none

STATUS: COMPLETE round=0
