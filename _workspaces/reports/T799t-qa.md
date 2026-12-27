# T799t QA Gate Report (Round 2)

## Verdict Summary
**PASS (round=2)** — All Round 0 soundness findings (`o2_licm_mir`, `o2_prop_unsigned_bounds`, `o2_fuse_agg_copy`) and all 5 Round 1 `taskgate.py` failures (narrow signed `LIR_INST_CONST` sign-extension in `isel_const_inst_val`, exact `-INT_MIN` literal handling in `LIR_INST_SSUB_OVERFLOW`, and `isel_peephole_mi.mi` golden update) are verified fixed and sound. Full `taskgate.py` inside `build-snap-T799t/` passed **100%** (`TOTAL 880 PASS 880 FAIL 0`, `BASELINE OK`, `archcheck` clean, `memgate PASS`, `smoke-check OK`, `TASKGATE T799t exit=0`).

## Audit Summary (Rounds 0–2)
1. **Round 0 soundness fixes (verified Round 1):**
   - `o2_licm_mir` (`compiler/opt/mod.ax:2290`): initializes `total_wr[l] = 1u32` for `MIR_LOCAL_ARG`, preventing hoisting of single-write mutable parameters out of loops while keeping read-only parameters loop-invariant.
   - `o2_prop_unsigned_bounds` / `o2_op_unsigned_ub` (`compiler/opt/mod.ax:2582, 2636, 3017`): initializes `total_wr[l] = 1u32` for `MIR_LOCAL_ARG` and requires strict domination (`cur_b != dbb`, `b != cbb`) for `g_has`/`gc_has`.
   - `o2_fuse_agg_copy` (`compiler/opt/mod.ax:3399-3440`): guards against intervening `StorageLive`/`StorageDead` on `dst_l` and any reference to `dst_l` in `(*st).rvalue` operands or projections.
2. **Round 2 fixes (verified Round 2):**
   - `isel_const_inst_val` (`compiler/target/x64/isel.ax:6042-6052`): normalizes narrow integer constants to `dst_ty_v` / `inst_ty_v` via `isel_norm_const_to_ty`, fixing narrow signed `i8`/`i16`/`i32` constant propagation after `-O2` inlining.
   - `LIR_INST_SSUB_OVERFLOW` (`compiler/target/x64/isel.ax:7268-7304`): `is_neg_min_lit` strictly matches `lhs == 0` and literal `LIR_INST_CONST` with raw `const_val == 1 << (bw - 1)` (`bw == 8/16/32`), so runtime `0 - x` overflow traps cannot be suppressed.
   - `tests/mc/isel_peephole/isel_peephole_mi.mi`: cleanly reflects promoted `slot 0` (`frame#80` / `frame#32`) with expected `+1` shift in subsequent promoted vregs.
3. **Adversarial & conformance coverage:**
   - All 7 tests in `tests/run/opt_inline_loops/` (including `qa_licm_ub_arg_soundness.ax` and `qa_mutated_loop_index_oob.ax`) pass across `--interp`, `-O0`, `-O1`, and `-O2`.
   - Benchmarks: `3.80x -> 3.09x` geomean vs `gcc -O1` (`iter_chain 7.6x <= 8x`, `generic_fn 3.8x <= 6x`, `closure_call 1.8x <= 3x`, `matrix 7.7x -> 6.2x`, `vec_push_index 6.5x -> 5.4x`); stage-3 self-build peak commit `+1.56%` (`< 5%` budget).

## Round 2 `taskgate.py` Results (`build-snap-T799t/`)
- Command: `python tools/taskgate.py --task T799t --changed @T799t-changed.txt --cache-dir ../_workspaces/artifacts/compiler-cache --json-out ../_workspaces/reports/T799t-taskgate-r2.json`
- **axtest:** **`TOTAL 880 PASS 880 FAIL 0 SKIP 0 XFAIL 0`** (542 test IDs, 16 under `selfhost/`; `WEAK-NATIVE: 0` in own/changed tests)
- **Baseline:** `BASELINE OK`, `Failing ids: none`
- **archcheck:** `clean (exit 0)` (`294 files scanned, 0 violations`)
- **smoke-check:** `OK`
- **memgate:** `PASS (exit 0, milestone M2, 5/5 workloads)`
- **Exit code:** **`TASKGATE T799t exit=0`**

## Files changed
- tests/run/opt_inline_loops/qa_licm_ub_arg_soundness.ax
- tests/run/opt_inline_loops/qa_mutated_loop_index_oob.ax

VERDICT: PASS round=2
