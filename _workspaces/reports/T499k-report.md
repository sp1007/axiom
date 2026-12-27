# T499k report

## Summary

Completed the behaviour-neutral Part 2 split of `compiler/mir/builder.ax` along its existing seams into `compiler/mir/lower/` (ADR-0054 D3), reusing `tools/refactor_equiv.py` (T499h) unchanged:

1. **Verbatim split of `compiler/mir/builder.ax` into 5 new modules under `compiler/mir/lower/`**:
   - `compiler/mir/lower/drops.ax` (643 lines; 562 verbatim body lines + 81 header/imports): scope cleanup, defers, drops, panic handlers & assert helpers (`mb_emit_scope_cleanup`, `mb_pop_scope`, `mb_pi_*`, `mb_emit_diverging_call`, `mb_hosted_panic_text`, `mb_emit_assert*`).
   - `compiler/mir/lower/patterns.ax` (1,886 lines; 1,723 verbatim body lines + 163 header/imports): match lowering, guard place registration/lookup, or-pattern locals/choices, scrutinee/move analysis (`mb_register_guard_place`, `mb_lookup_guard_place`, `mb_register_or_local`, `mb_lookup_or_local`, `mb_register_or_choice`, `mb_lookup_or_choice`, `mb_build_match_scrutinee`, `mb_collect_noncopy_pat_syms`, `mb_block_may_move_syms`, `mb_expr_may_move_syms`, `mb_match_has_moving_guard`), and pattern local declaration / decision tree lowering (`mb_declare_pat_locals`, `mb_pat_test_in_place`, `mb_predeclare_or_pat_locals`, `mb_pat_register_guard_places`, `mb_pat_bind_in_place`, `mb_build_pat_match_in_place`, `mb_build_pat_match`).
   - `compiler/mir/lower/control.ax` (3,140 lines; 2,878 verbatim body lines + 262 header/imports): loop scope helpers (`mb_push_loop`, `mb_find_loop`), control-flow/call expression lowering (`mb_build_control_or_call_expr`, `mb_unwind_cond_temps`, `mb_build_match_loop_jump_try_closure_expr`), and statement/block/closure builders (`mir_build_stmt`, `mir_build_block`, `mir_build_closure`).
   - `compiler/mir/lower/calls.ax` (3,544 lines; 3,231 verbatim body lines + 313 header/imports): intrinsic, SIMD/FMA/target-feature, atomic, volatile, constant-time barrier, `std.arch.x86_64`, inline asm, `drop_in_place`, generic fn const redirect, and global allocator call lowering (`mb_intr_*`, `mb_try_build_intrinsic_call`, `mb_simd_*`, `mb_try_build_simd_*`, `mb_build_intrinsic_mir_op`, `mb_try_build_volatile_call`, `mb_try_build_ct_barrier_call`, `mb_try_build_x86_64_arch_call`, `mb_build_inline_asm`, `mb_try_build_atomic_*`, `mb_try_build_drop_in_place`, `MbGlobalAlloc`, `mb_ga_*`, `mb_try_build_global_alloc_call`).
   - `compiler/mir/lower/mono.ax` (3,210 lines; 3,022 verbatim body lines + 188 header/imports): trait default instantiation (`MB_SELF_PARAM_INDEX`, `mb_self_impl_const`, `mb_instantiate_default`), `@multiversion` dispatcher/helper builders (`mb_mv_*`, `mb_build_mv_helper_body`, `mb_build_mv_dispatcher_body`), generic/mono/drop-instantiation helpers (`mb_mono_find_or_create`, `mb_instantiate_drop_for_ty`, `mb_scan_or_rewrite_calls`, `mb_dedup_mono_names`, `mir_drain_mono_worklist`), and comptime call resolution (`MirCallTarget`, `mb_ct_*`, `mir_comptime_resolve_call`, `mir_comptime_impl_args`).
   - `compiler/mir/builder.ax` (4,157 lines, down from 15,832 lines): stays the entry module (shared state types, core helpers, symbol table, item/attr lookup, `mir_build_expr` dispatch, `mir_build_fn_subst`, `mir_build_fn`, `mir_build_expr_body`, async mono entrypoints). Re-exports moved `pub` items via `pub use` so `compiler/mir/mod.ax` and all external importers compile untouched.
   - Existing `compiler/mir/lower/{consts,places,rvalues}.ax` had only their cross-seam `use` paths updated to point directly at the moved modules (no body lines changed).
   - Zero logic edits, zero diagnostic code/message changes, zero renames; 78 cross-seam symbols gained `pub` visibility modifiers only.

2. **Line-Move Counts (`git diff --diff-algorithm=histogram --numstat` & file line counts)**:
   - `compiler/mir/builder.ax`: **15,832 -> 4,157 lines** (`-11,747` lines removed [11,416 verbatim body lines + 331 unused header/import lines], `+72` lines added [cross-seam `use`/`pub use` lines + `pub` visibility modifiers]; net `-11,675` lines).
   - Added under `compiler/mir/lower/`: **12,423 lines total** (**11,416 verbatim body lines** + 1,007 header/import/`@intrinsic` lines):
     - `compiler/mir/lower/drops.ax`: 643 lines (562 body + 81 header/imports)
     - `compiler/mir/lower/patterns.ax`: 1,886 lines (1,723 body + 163 header/imports)
     - `compiler/mir/lower/control.ax`: 3,140 lines (2,878 body + 262 header/imports)
     - `compiler/mir/lower/calls.ax`: 3,544 lines (3,231 body + 313 header/imports)
     - `compiler/mir/lower/mono.ax`: 3,210 lines (3,022 body + 188 header/imports)
   - Import-only updates in existing Part 1 seam modules (net 0 lines):
     - `compiler/mir/lower/consts.ax`: `+5 / -5` (965 lines)
     - `compiler/mir/lower/places.ax`: `+8 / -8` (2,708 lines)
     - `compiler/mir/lower/rvalues.ax`: `+21 / -21` (2,210 lines)
   - Exact body balance: `11,416` verbatim body lines removed from `builder.ax` == `562 + 1,723 + 2,878 + 3,231 + 3,022 = 11,416` verbatim body lines added under `compiler/mir/lower/`.
   - Every file in `compiler/mir/` is now well below ~6k lines (largest: `compiler/mir/builder.ax` at 4,157 lines).

3. **Documentation & maps**:
   - `compiler/README.md`: added module map rows for `compiler/mir/lower/{calls,control,drops,mono,patterns}.ax`.
   - `tools/archcheck_rules.txt`: updated comment to cite T499j + T499k.
   - `tools/affected_map.txt`: updated comment to cite T499j + T499k.

## Files changed

- compiler/README.md
- compiler/mir/builder.ax
- compiler/mir/lower/calls.ax
- compiler/mir/lower/consts.ax
- compiler/mir/lower/control.ax
- compiler/mir/lower/drops.ax
- compiler/mir/lower/mono.ax
- compiler/mir/lower/patterns.ax
- compiler/mir/lower/places.ax
- compiler/mir/lower/rvalues.ax
- tools/affected_map.txt
- tools/archcheck_rules.txt

## Tests

All compiler builds, equivalence checks, and `axtest.py` runs were executed in the isolated snapshot `build-snap-T499k/` (based on HEAD `19e99729` + only T499k changes, with all 47 selfhost bundle generators / 163 files regenerated cleanly in 35.1s with no generator edits needed):

- **Stage-3 fixed point** (`python .claude/skills/axiom-tasks/scripts/build_locked.py -- python tools/build_axiomc.py --root build-snap-T499k --out build-snap-T499k/build --stage0 build-snap-T499k/build/axiom0.exe --stage 3 --cache-dir _workspaces/artifacts/compiler-cache`):
  - Initial reduced stage-1 bundle hit `axiomc1: stage-1 stub reached #00457`; `build_axiomc.py` automatically rebuilt stage 1 from the complete bundle.
  - `STAGE1 OK`: `build-snap-T499k/build/axiomc1.exe` (51,311,104 bytes, sha256 `e87342e9e8273e35`)
  - `STAGE2 (O1) OK` & `STAGE3 (O1) OK`: `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 74abba71b7d1d1427835b59789191d5ed56a6632c99c936c8d98e73f58e63d69` (11,340,800 bytes)
  - `STAGE0-GUARD OK: axiomc1 and B produced byte-identical .exe on 7 smoke program(s) (O1, incl. Xin chào thế giới)`
  - `BUILD-AXIOMC OK: build-snap-T499k/build/axiomc2.exe`
- **Full-corpus refactor equivalence** (`python tools/refactor_equiv.py --before _workspaces/artifacts/compiler-cache/axiomc2_O1_da42544fa0b5c7c3.exe --after build-snap-T499k/build/dir_stage2_O1/axiomc2.exe --root build-snap-T499k --jobs 2`):
  - `before` binary is the exact cached T499j / HEAD `b1955721` `axiomc2` (`sha256` prefix `58b1eff0fc5c1be6`, matching T499j report).
  - `REFACTOR-EQUIV OK: 1812 files checked (1812 MIR, 1718 exe, 4 baseline-nondet-typeid MIR normalized, 10 both-failed-identically, 0 diffs) in 414.2s`
- **Targeted `axtest.py`** (`mir selfhost/mir selfhost/own_mir_verify` with `--root build-snap-T499k --compiler build-snap-T499k/build/axiomc2.exe`):
  - `TOTAL 373 PASS 373 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`)
- **Smoke `axtest.py`** (`--smoke --seed 0` with `--root build-snap-T499k --compiler build-snap-T499k/build/axiomc2.exe`):
  - `TOTAL 60 PASS 60 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 1`)
- **Static checks**:
  - `python tools/archcheck.py`: `archcheck: 293 files scanned, 0 violations`
  - `python tools/axtest_affected.py --check-map`: `MAP-CHECK OK`

## Spec deviations

none

## Follow-ups

- Reduced stage-1 stub list should be refreshed separately when convenient (`python tools/bootstrap.py --record-stage1-stubs --seed <axiomc2.exe>`).
- Note: HEAD advanced from `b1955721` (T499j) to `19e99729` (T558u) before `build-snap-T499k/` was created; `refactor_equiv.py` against `b1955721`'s cached `axiomc2` still returned 0/1812 diffs.

STATUS: COMPLETE round=0
