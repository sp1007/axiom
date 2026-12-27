# T499l report

## Summary

Completed the behaviour-neutral split of `compiler/interp/interp.ax` along its existing seams into `compiler/interp/exec/` (ADR-0054 D3), reusing `tools/refactor_equiv.py` (T499h) unchanged:

1. **Verbatim split of `compiler/interp/interp.ax` into 4 new modules under `compiler/interp/exec/`**:
   - `compiler/interp/exec/intrinsics.ax` (990 lines; 910 verbatim body lines + 80 header/imports): core intrinsic name table & evaluation (`CORE_INTRINSIC_BYTES`, `core_name_eq`, `core_name_is_op`, `func_has_intrinsic_attr`, `eval_core_intrinsic`), deterministic CPUID/XGETBV simulation (`INTERP_ARCH_STR_BYTES`, `interp_arch_sv_eq`, `interp_sim_cpuid_count`, `interp_sim_xgetbv`, `interp_try_eval_arch_cpuid_xgetbv`), and `catch_unwind`/panic intrinsics (`interp_sv_is_str`, `interp_catch_result_layout`, `interp_catch_write_err`, `interp_try_eval_panic_intrinsic`).
   - `compiler/interp/exec/simd.ax` (1,192 lines; 1,046 verbatim body lines + 146 header/imports): lane-by-lane `Vector<T, N>` / `Mask<N>` SIMD evaluator (`SIMD_TRAP_*`, `simd_*`, `exec_assign_simd`).
   - `compiler/interp/exec/stmt.ax` (2,723 lines; 2,455 verbatim body lines + 268 header/imports): MIR assign/rvalue/atomic/builtin statement execution (`place_is_shared_mut_static`, `exec_assign_use`, `exec_assign_aggregate`, `exec_assign_repeat`, `exec_assign_ref`, `exec_assign_len`, `operand_type_id`, `exec_assign_binop`, `exec_assign_unop`, `exec_assign_cast`, `exec_atomic_stmt`, `exec_builtin_call`, `exec_single_mir_stmt`) and dynamic capability locks (`capfe_slot`, `interp_cap_*`, `interp_caplock_*`).
   - `compiler/interp/exec/sched.ax` (2,828 lines; 2,691 verbatim body lines + 137 header/imports): cooperative thread/task/fiber scheduler, concurrent pairs, futexes, AIO waiters, and unwind routing (`mir_body_map_mut_ptr`, `INTERP_THREAD_PREFIX_BYTES`, `sv_has_prefix`, `sv_first_digit`, `interp_classify_thread_fn`, `prepare_call_args_from_term`, `exec_task_terminator`, `bb_is_pairable_thread_call`, `exec_concurrent_pair`, `SCHED_STATE_*`, `FIBER_ST_*`, `SchedFrame`, `SchedThread`, `InterpThreadSched`, `program_uses_host_threads`, `resolve_callee_impl_fn`, `sched_*`).
   - `compiler/interp/interp.ax` (4,056 lines, down from 11,392 lines): stays the entry module (shared state types, TLS slots, `w_*_u64` / `u128` / `i128` raw arithmetic helpers, output helpers, `find_func_by_symbol`, placement/init tracking, `eval_operand_u64`/`u128`, `eval_call_into`/`eval_call`, `interp_async_tag_offset`, `exec_mir_body`, `interp_run_with_ctx`/`interp_run`, `InterpConstEvalCtx`, `interp_eval_const_expr_into`, `interp_bind_const_locals`, `interp_comptime_lift_check`). None of the items imported by `compiler/interp/mod.ax` or `compiler/interp_opt/session.ax` moved, so external importers compile untouched.
   - Existing `compiler/interp/exec/reflect.ax` (1,000 lines) was not modified.
   - Zero logic edits, zero diagnostic code/message changes, zero renames; 38 cross-seam symbols gained `pub` visibility modifiers only.

2. **Line-Move Counts (`git diff --diff-algorithm=histogram --numstat` & file line counts)**:
   - `compiler/interp/interp.ax`: **11,392 -> 4,056 lines** (`-7,522` lines removed [7,102 verbatim body lines + unused header/import lines], `+186` lines added [cross-seam `use` lines + `pub` visibility modifiers]; net `-7,336` lines).
   - Added under `compiler/interp/exec/`: **7,733 lines total** (**7,102 verbatim body lines** + 631 header/import/`@intrinsic` lines):
     - `compiler/interp/exec/intrinsics.ax`: 990 lines (910 body + 80 header/imports)
     - `compiler/interp/exec/simd.ax`: 1,192 lines (1,046 body + 146 header/imports)
     - `compiler/interp/exec/stmt.ax`: 2,723 lines (2,455 body + 268 header/imports)
     - `compiler/interp/exec/sched.ax`: 2,828 lines (2,691 body + 137 header/imports)
   - Exact body balance: `7,102` verbatim body lines removed from `compiler/interp/interp.ax` == `910 + 1,046 + 2,455 + 2,691 = 7,102` verbatim body lines added under `compiler/interp/exec/`. (`3,792` body lines remain in `interp.ax`; `3,792 + 7,102 = 10,894 == 11,392 - 498`.)
   - Every file under `compiler/interp/` is now well below ~6k lines (largest: `compiler/interp/interp.ax` at 4,056 lines).

3. **Documentation & maps**:
   - `compiler/README.md`: added module map rows for `compiler/interp/exec/{intrinsics,reflect,sched,simd,stmt}.ax`.
   - `tools/archcheck_rules.txt`: added comment noting `compiler/interp/exec/` remains in the `interp` layer (T499l).
   - `tools/affected_map.txt`: added comment noting `compiler/interp/exec/` inherits the `compiler/interp` row (T499l).

## Files changed

- compiler/README.md
- compiler/interp/exec/intrinsics.ax
- compiler/interp/exec/sched.ax
- compiler/interp/exec/simd.ax
- compiler/interp/exec/stmt.ax
- compiler/interp/interp.ax
- tools/affected_map.txt
- tools/archcheck_rules.txt

## Tests

All compiler builds, equivalence checks, and `axtest.py` runs were executed in the isolated snapshot `build-snap-T499l/` (based on HEAD `17554060` + only T499l changes, with all 47 selfhost bundle generators / 163 files regenerated cleanly in 26.6s with no generator edits needed):

- **Stage-3 fixed point** (`python .claude/skills/axiom-tasks/scripts/build_locked.py -- python tools/build_axiomc.py --root build-snap-T499l --out build-snap-T499l/build --stage 3 --cache-dir _workspaces/artifacts/compiler-cache`):
  - Initial reduced stage-1 bundle hit `axiomc1: stage-1 stub reached #00457`; `build_axiomc.py` automatically rebuilt stage 1 from the complete bundle.
  - `STAGE1 OK`: `build-snap-T499l/build/axiomc1.exe` (51,336,704 bytes, sha256 `aebe0dd167f64790`)
  - `SEED-A (O1) OK`, `STAGE2 (O1) OK`, `STAGE3 (O1) OK`: `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 8ca2cdfd0dc55b8b4a22fa7864a4aafe5e6b299d84471acf95be8dbda0808fcf` (11,347,456 bytes)
  - `STAGE0-GUARD OK: axiomc1 and B produced byte-identical .exe on 7 smoke program(s) (O1, incl. Xin chào thế giới)`
  - `BUILD-AXIOMC OK: build-snap-T499l/build/axiomc2.exe`
- **Full-corpus refactor equivalence** (`python tools/refactor_equiv.py --before _workspaces/artifacts/compiler-cache/axiomc2_O1_bf2a543762e37906.exe --after build-snap-T499l/build/dir_stage2_O1/axiomc2.exe --root build-snap-T499l --jobs 2`):
  - `before` binary is the cached HEAD `17554060` `axiomc2` (`sha256` prefix `e9a6fe9a8d4e0a02`, 11,347,456 bytes; also selected as `SEED: hit` by `build_axiomc.py`).
  - `REFACTOR-EQUIV OK: 1814 files checked (1814 MIR, 1720 exe, 6 baseline-nondet-typeid MIR normalized, 10 both-failed-identically, 0 diffs) in 393.4s`
  - (Initial attempt against the older `axiomc2_O1_8a69a5609f4e3b23.exe` from pre-T558e `19e99729` differed only on T558e's 2 new tests `tests/run/derive_trait_method/copy_enum_ops.ax` and `derive_and_ops.ax`.)
- **Targeted `axtest.py`** (`selfhost/interp selfhost/interp_opt` with `--root build-snap-T499l --compiler build-snap-T499l/build/axiomc2.exe`):
  - `TOTAL 9 PASS 9 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`)
- **Smoke `axtest.py`** (`--smoke --seed 0` with `--root build-snap-T499l --compiler build-snap-T499l/build/axiomc2.exe`):
  - `TOTAL 60 PASS 60 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 1`)
- **Static checks**:
  - `python tools/archcheck.py`: `archcheck: 293 files scanned, 0 violations`
  - `python tools/axtest_affected.py --check-map`: `MAP-CHECK OK`

## Spec deviations

none

## Follow-ups

- Reduced stage-1 stub list should be refreshed separately when convenient (`python tools/bootstrap.py --record-stage1-stubs --seed <axiomc2.exe>`).

STATUS: COMPLETE round=0
