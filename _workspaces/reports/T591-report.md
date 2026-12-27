# T591 — E14.6 — Ownership and capability checks on trait method default bodies

STATUS: COMPLETE round=0

## Summary
Implemented ADR-0067 D5 so both `check` and `build` (including `--low-memory` and `--jobs 4`) run the full unsafe, MIR verification, capability, definite-initialisation/move, ownership-verifier, and drop-elaboration/drop-flag checks on every trait method default body once (with `Self` as a type parameter bounded by the trait and its supertraits), including unused traits, generic traits, and `async` default methods. Also deduplicated `unsafe` pass diagnostics inside impl members and checked closures inside default bodies and associated `const` initialisers.

## Changes
1. **`compiler/driver/stages/frontend.ax`**:
   - In `pipe_fill_async_hir_pat_names`: extended the item loop to also fill pattern binding names on `async` default methods inside `HIR_ITEM_TRAIT`.
   - In `pipeline_stage_own`: added a `HIR_ITEM_TRAIT` branch gated by the existing `own_in_scope` module filter (`lm_active_fid_lo..lm_active_fid_hi` or `filter_fid`). For every `HIR_ITEM_FN` member with a non-null `body`:
     - Builds MIR into the per-function scratch arena `own_mir_arena` (ADR-0064) using `mir_build_async_pre_body(..., 0 as *mut MonoEngine)` for `async` default methods and `mir_build_fn_subst(..., 0 as *mut MonoEngine, empty_subst)` for non-`async` default methods.
     - Runs `verify_mir`, `session_mark_body_copy_locals`, `own_guards_build` + `pipe_fill_mir_local_names` + `own_cap_check_guarded`, `own_check_init_only` (which applies `Self: Copy` and trait/method `Copy` scopes via `own_copy_scope_of`), and (when error-free) `verify_mir_own`, `verify_mir_cap`, plus `session_drop_elaborate_body` + `verify_mir_drop_flags` for non-`async` default methods.
     - Resets `own_mir_arena` via `backend_fn_arena_reset` after each default body and records `mem_detail` watermarks.
2. **`compiler/own/unsafe.ax`**:
   - Added `checked_bodies: PtrU32Map` to `UnsafeChecker` (reset in `refill_reset_caches` and freed at the end of `unsafe_check`) so every `HirBlock` body is checked at most once. Because `hir_postprocess_items` shallow-clones `HIR_ITEM_IMPL` members to top-level `hir.items` sharing the same `body` pointer, checking `HIR_ITEM_IMPL` members first and recording `mbdy` prevents duplicate `AX_UNSAFE_REQUIRED` / concurrency / `AX_TRAIT_UNSATISFIED_BOUND` diagnostics.
   - Skipped lifted closure `HIR_ITEM_FN` items (`symbol` in `[0x40000000, 0x50000000)`) in `unsafe_check_item` since their bodies are already checked via `HIR_EXPR_CLOSURE` inside their enclosing item.
   - Added `HIR_ITEM_TRAIT` handling in `unsafe_check_item` (checking both default `HIR_ITEM_FN` bodies and associated `HIR_ITEM_CONST` initialisers), in `c.unsafe_fns` indexing (so trait `unsafe fn` declarations are indexed), and in the T558r `async`-with-`.await` pre-check loop (also deduplicated via `checked_bodies`).
3. **Non-item bodies audit (closures in default bodies & associated `const` initialisers)**:
   - **Closures inside trait default bodies**: Typeck lifts every `HIR_EXPR_CLOSURE` inside a trait default body to a top-level `HIR_ITEM_FN` item in `hir.items` (`symbol` in `[0x40000000, 0x50000000)`) and records the enclosing `Self: Copy` / generic `Copy` scope in `thir.copy_scopes`. Therefore `pipeline_stage_own` already builds MIR and runs full capability/move/init/verifier checks on lifted closures in both `check` and `build`, while `unsafe_check_item` now checks them once via `HIR_EXPR_CLOSURE` inside the trait default body. Verified by `tests/ui/trait_default_own/closure_in_default_err.ax` and `tests/run/trait_default_own/valid_default_bodies.ax`.
   - **Associated `const` initialisers**: Impl associated `const` items are shallow-cloned into top-level `hir.items` by `hir_postprocess_items` and checked by `unsafe_check_item` (`HIR_ITEM_CONST`) and comptime evaluation. Trait associated `const` default initialisers are NOT cloned to top-level `hir.items` and were previously skipped by `unsafe_check_item`; adding `mk == HIR_ITEM_CONST` under `HIR_ITEM_TRAIT` in `unsafe_check_item` closes that gap (verified by `tests/ui/trait_default_own/trait_assoc_const_unsafe_err.ax`). Neither top-level nor associated `const` initialisers build MIR in `pipeline_stage_own` (they are evaluated by comptime, not lowered to runtime functions).
4. **Std default bodies**:
   - No std trait default bodies failed the new checks; Stage-3 bootstrap and fixed-point passed cleanly without any std edits.

## Verification
- **Stage-3 build (`build-snap-T591`)**: `FIXED-POINT (O1) OK` (`sha256=e68ca284a22fb7a90cf3b83420bcefe87d6754400beaa7f775d90678d1415371`, 7305728 bytes), `STAGE0-GUARD OK`.
- **Targeted `axtest.py`**:
  - `run/trait_default_own` + `ui/trait_default_own`: `TOTAL 24 PASS 24 FAIL 0` (`WEAK-NATIVE 0`).
  - `ui/copy_generic` + `selfhost/own_mir_verify`: all PASS (`73/73`).
  - Exact single-diagnostic verification across all 13 UI error cases x 4 modes (`check`, `build`, `build --low-memory`, `build --jobs 4`): `52/52` reported `error[<CODE>]` exactly once (`1 error, 0 warnings`).
- **`tools/archcheck.py`**: `294 files scanned, 0 violations`.
- **`axtest.py --smoke`**: `TOTAL 59 PASS 59 FAIL 0` (`WEAK-NATIVE 0`).
- **`taskctl.py changes T591`**: exit 0 (all 24 changed files + report accounted for).
- **`harness_check.py`**: `HARNESS OK`.

## Files changed
- compiler/driver/stages/frontend.ax
- compiler/own/unsafe.ax
- tests/run/trait_default_own/valid_default_bodies.ax
- tests/ui/trait_default_own/async_default_err.ax
- tests/ui/trait_default_own/closure_in_default_err.ax
- tests/ui/trait_default_own/generic_trait_err.ax
- tests/ui/trait_default_own/impl_bound_dedup.ax
- tests/ui/trait_default_own/impl_unsafe_dedup.ax
- tests/ui/trait_default_own/jobs4_build.test
- tests/ui/trait_default_own/low_memory_build.test
- tests/ui/trait_default_own/row1_dangling_view.ax
- tests/ui/trait_default_own/row1_dangling_view_build.test
- tests/ui/trait_default_own/row2_cap_conflict_mut.ax
- tests/ui/trait_default_own/row2_cap_conflict_mut_build.test
- tests/ui/trait_default_own/row3_move_field_uaf.ax
- tests/ui/trait_default_own/row3_move_field_uaf_build.test
- tests/ui/trait_default_own/row4_move_param_uaf.ax
- tests/ui/trait_default_own/row4_move_param_uaf_build.test
- tests/ui/trait_default_own/row5_uninit_use.ax
- tests/ui/trait_default_own/row5_uninit_use_build.test
- tests/ui/trait_default_own/trait_assoc_const_unsafe_err.ax
- tests/ui/trait_default_own/trait_default_unsafe_err.ax
- tests/ui/trait_default_own/unused_trait_build.test
- tests/ui/trait_default_own/unused_trait_err.ax
