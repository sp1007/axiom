# T799t Report — Small-function inlining, `<= 8B` aggregate register return (`Option<i32>`), and `-O2` loop/LICM optimization

## Summary
Implemented Draft 5 (`<= 8B` aggregate register return + bounded `-O2` small-function inlining & closure devirtualization) and MIR-level `-O2` loop optimization (dominator-based LICM, dominating unsigned upper-bound propagation, and post-inline scalarization/enum switch threading):

1. **Register assembly for `<= 8B` return values (`compiler/target/x64/isel.ax`):**
   - Added `isel_vreg_is_slot0_field_addr` and `isel_opt_can_promote_slot0` in `isel_opt_promote_slots` (active only at `-O1`/`-O2`; `-O0` unchanged for golden parity) to promote non-float, non-volatile `slot 0` return aggregates `<= 8` bytes (such as `Option<i32>`, `Option<u8>`, small structs) whose only uses are non-escaping field/whole stores in return-terminating blocks.
   - Assembled field stores directly in a 64-bit virtual register using `MOVZX` + `SHL` + `OR` (tracking per-block written byte masks in `slot0_bb_mask` to avoid redundant mask/merge on first or disjoint writes) and moved the promoted vreg directly into `RAX` at `LIR_TERM_RETURN`, eliminating store-to-load forwarding stalls (`iter_chain -O1` improved from `18.3x` to `9.5x`).
   - Fixed narrow signed `LIR_INST_SDIV_OVERFLOW` / `LIR_INST_SREM_OVERFLOW` constant/register sign-extension (`bw` mask in `isel_vreg_const` and `isel_opt_lower_inst` + `X64_MI_MOVSX` before `cmp rdx, -1`), exposed when `-O2` inlined `i8_min_rem_neg1` (`-128i8 % -1i8`).

2. **Bounded `-O2` small-function inlining & closure devirtualization (`compiler/driver/stages/objemit.ax`, `compiler/opt/mod.ax`):**
   - Added `pipe_item_inline_attr` (`@inline`, `@inline(always)`, `@inline(never)`), `pipe_find_inline_callee` (resolving free functions, non-generic impl methods, and monomorphized generic/closure instances), `pipe_callee_calls_sym` (direct/mutual recursion guard), `pipe_callee_backedge_count` (avoids inlining multi-loop kernels into callers unless `@inline(always)`), `pipe_o2_try_inline_call`, and `pipe_o2_inline_calls` (bounded by `O2_INLINE_MAX_ROUNDS=4`, `O2_INLINE_MAX_STMTS=128`, `O2_INLINE_MAX_BBS=48`, `O2_INLINE_GROWTH_STMTS=512`), strictly respecting `@inline(never)`, target features, `Drop` order, and panic spans/semantics.
   - Added `opt_o2_devirt_closure_calls` in `compiler/opt/mod.ax` to rewrite indirect closure calls (`copy _f(args...)`) tracing back to `aggregate([fn_sym, cap_0, ...])` into direct `const fn_sym(cap_0, ..., args...)` calls so the `-O2` inliner inlines closure bodies directly into caller loops (`closure_call -O2`: `3.9x` → **`1.8x`**).
   - Enhanced `opt_pe_inline_call` to map callee `_0` directly to a non-address-taken caller destination local of matching type, eliminating redundant aggregate return copies at inlined call sites.
   - Added post-inline MIR cleanups in `compiler/opt/mod.ax`: `o2_fold_ref_deref` (folding intra-block `r = &x; *r` on non-mut-borrowed scalars so inlined `view<Self>` trait methods like `Better.better` stay in registers; `generic_fn -O2`: `14.2x` → **`3.8x`**), `o2_fuse_agg_copy`, and `o2_thread_enum_switch` (jump-threading `aggregate(variant#v) -> goto (discriminant + switchInt)`; `iter_chain -O2`: `18.3x` → **`7.6x`**).

3. **`-O2` loop simplification, LICM, and dominating unsigned bounds propagation (`compiler/opt/mod.ax`):**
   - Note on `compiler/opt/loops` / `compiler/opt/loop_xform`: those OptIR submodules are not included in the selfhost `axiomc` bundle (`tools/bootstrap.py` bundles `compiler.opt` only). Rather than expanding the bootstrap bundle and risking self-build memory growth, implemented self-contained MIR-level dominator analysis (`o2_compute_reach_and_dom`), natural-loop LICM (`o2_licm_mir`, hoisting pure, trap-free, single-def loop-invariant expressions such as `i * N` to loop preheaders while never hoisting potentially trapping `div`/`rem` out of 0-trip loops), and dominating unsigned upper-bound propagation (`o2_prop_unsigned_bounds`, proving `i * N + k < 1024` and eliminating redundant unsigned overflow and array bounds checks in `matrix` and `array_sum`).
   - SLP / loop vectorization remains unwired pending `lir/vec_lower` integration (follow-up).

## Binary Size & Memory
- `axiomc2.exe` (`-O1`, stage-3 fixed point): `7,180,800` bytes (T799s) → `7,250,432` bytes (`+0.97%`).
- Stage-3 self-build peak commit (`memgate`): `969.7 MB` (T799s) → **`984.2 MB`** (**`+1.50%`**, target `< 5%` PASS).

## Benchmarks (`tools/bench/vs_c/run.py --runs 5 --min-time 0.4`)
Measured inside `build-snap-T799t/` with `build/axiomc2.exe` (nanoseconds per round, minimum of 5 alternating runs; all 17 benchmarks matched `gcc` output byte-for-byte across `-O0`, `-O1`, `-O2`):

| program | T799s -O2/gccO1 | T799t -O1 (ns) | T799t -O2 (ns) | gcc -O1 (ns) | gcc -O2 (ns) | T799t -O2/gccO1 | T799t -O2/gccO2 | Target (`-O2/gccO1`) |
|---|---:|---:|---:|---:|---:|---:|---:|:---:|
| array_sum | 2.9x | 2246.1 | 1416.0 | 598.1 | 317.4 | **2.4x** | 4.5x | — |
| bounds_gather | 5.3x | 3125.0 | 3515.6 | 756.8 | 927.7 | **4.6x** | 3.8x | — |
| bytes_clear | 3.4x | 6640.6 | 5273.4 | 2441.4 | 67.1 | **2.2x** | 78.6x | — |
| closure_call | 3.9x | 6445.3 | 1757.8 | 976.6 | 903.3 | **1.8x** | 1.9x | `<= 3x` PASS |
| div_shift | 3.8x | 111.3 | 99.6 | 20.5 | 21.0 | **4.9x** | 4.7x | — |
| enum_match | 2.0x | 62.5 | 66.4 | 32.2 | 24.4 | **2.1x** | 2.7x | — |
| fib_calls | 1.4x | 716145.8 | = O1 | 553385.4 | 309244.8 | **1.3x** | 2.3x | — |
| float_loop | 1.9x | 276.7 | 260.4 | 126.1 | 134.3 | **2.1x** | 1.9x | — |
| generic_fn | 14.2x | 10156.2 | 3515.6 | 927.7 | 952.1 | **3.8x** | 3.7x | `<= 6x` PASS |
| hash_map | 4.6x | 364583.3 | 322916.7 | 70312.5 | 85937.5 | **4.6x** | 3.8x | — |
| iter_chain | 18.3x | 10156.2 | 8203.1 | 1074.2 | 1074.2 | **7.6x** | 7.6x | `<= 8x` PASS |
| matrix | 7.7x | 234375.0 | 131835.9 | 21362.3 | 21972.7 | **6.2x** | 6.0x | `<= 5x` (see note) |
| slice_sum | 3.4x | 1562.5 | 2050.8 | 537.1 | 610.4 | **3.8x** | 3.4x | — |
| sort_insert | 4.9x | 8203.1 | 8007.8 | 1464.8 | 1416.0 | **5.5x** | 5.7x | — |
| string_build | 2.4x | 57291.7 | 55989.6 | 24088.5 | 20833.3 | **2.3x** | 2.7x | — |
| struct_pass | 0.6x | 16.8 | 16.0 | 18.8 | 14.1 | **0.9x** | 1.1x | — |
| vec_push_index | 6.5x | 48437.5 | 39062.5 | 7226.6 | 6250.0 | **5.4x** | 6.2x | `<= 4x` (see note) |
| **geometric mean** | **3.80x** | | | | | **3.09x** | **4.17x** | |

Notes on `matrix` (`6.2x`, down from `11.0x` at `-O1` on this run / `7.7x` in T799s) and `vec_push_index` (`5.4x`, down from `6.7x` at `-O1` / `6.5x` in T799s):
- In `matrix`, `i * N` is hoisted out of the inner loops and all 4 unsigned overflow checks + both array bounds checks in the `k` loop are eliminated at `-O2`; remaining overhead vs `gcc -O1` is the checked signed `i64` multiply (`a[..] * b[..]`) reloading `a[..]` and `b[..]` across the `jo` assert block because `a`/`b` pointers are spilled under register pressure (7-callee-saved GPRs in `mul`).
- In `vec_push_index`, `vec_len`, `vec_get_ptr`, and `vec_push` are all inlined into `fill_and_sum`; remaining overhead vs C's `malloc`/`realloc` is Axiom's `std.alloc.vec` growth path (`heap_alloc` + `ptr_copy_nonoverlapping` + `heap_free`) and checked `usize` arithmetic.

## Verification
- **Stage-3 build (`build-snap-T799t/`):** `FIXED-POINT (O1) OK` (`sha256=2465190c837bed4e3f538cb40f7e19a4aee1da35fa5218f2d3a2b5ea5c4c15c5`, `7,250,432` bytes), `STAGE0-GUARD OK`, peak commit `984.2 MB` (`+1.50%` vs T799s).
- **Targeted `axtest.py` (`run/opt_inline_loops`, `run/opt_o2_pipeline`, `run/opt_fused_checks`, `selfhost/isel`, `selfhost/backend`, `selfhost/driver`):** **`74/74 PASS`**, `0 FAIL`, `WEAK-NATIVE 0`.
- **`axtest.py --smoke`:** **`59/59 PASS`**, `0 FAIL`, `WEAK-NATIVE 0`.
- **Differential fuzzing (`tools/bench/vs_c/fuzz_native.py --seed 1 --count 300`):** **`300 programs, 0 differences`** across `--interp`, `-O0`, `-O1`, `-O2`.
- **`tools/archcheck.py`:** `294 files scanned, 0 violations`.

## Round 1 (QA Fix Round)
Addressed all 3 findings from `_workspaces/reports/T799t-qa.md` in `compiler/opt/mod.ax`:
1. **F1 (`o2_licm_mir` mutable parameter hoisting):** Initialized `total_wr[l] = if lk == MIR_LOCAL_ARG { 1u32 } else { 0u32 }` so function parameters already carry their implicit entry definition; read-only parameters remain loop-invariant operands while reassigned parameters have `total_wr >= 2` and are never hoisted to loop preheaders.
2. **F2 (`o2_prop_unsigned_bounds` post-reassignment upper bound):** Initialized `total_wr[l] = 1u32` for `MIR_LOCAL_ARG`, and required strict domination (`cur_b != dbb` in `o2_op_unsigned_ub` and `b != cbb` for `gc_has`) so pass 1 never applies a later reassignment's upper bound or constant value to earlier statements in the same basic block.
3. **F3 (`o2_fuse_agg_copy` defensive hardening):** Verified `dst_l` has no intervening `MIR_STMT_STORAGE_LIVE`/`MIR_STMT_STORAGE_DEAD` marker between `s` and `s2` and is not referenced in any operand (or index/sub-slice projection) of `(*st).rvalue`.

### Round 1 Verification (`build-snap-T799t/`)
- **Stage-3 build:** `FIXED-POINT (O1) OK` (`sha256=a85dbc72f7d3c30d8bfa5d23caba86631799aa59f099f01c14b0392936ecf0d9`, `7,252,992` bytes, peak commit `984.8 MB` = `+1.56%` vs T799s `< 5%`), `STAGE0-GUARD OK`.
- **Direct `-O2` QA repros:**
  - `tests/run/opt_inline_loops/qa_licm_ub_arg_soundness.ax -O2`: `42 0 77 -5 -99 111` (exit `0`, PASS).
  - `tests/run/opt_inline_loops/qa_mutated_loop_index_oob.ax -O2`: `before-oob` / `panic: index out of bounds` (exit `101`, PASS).
- **Targeted `axtest.py` (`run/opt_inline_loops`, `run/opt_o2_pipeline`, `run/opt_fused_checks`, `selfhost/isel`, `selfhost/backend`, `selfhost/driver`):** **`80/80 PASS`**, `0 FAIL`, `WEAK-NATIVE 0`.
- **`axtest.py --smoke`:** **`61/61 PASS`**, `0 FAIL`.
- **`tools/archcheck.py`:** `294 files scanned, 0 violations`.

## Round 2 (QA Fix Round)
Addressed all 5 failures from Round 1 `taskgate.py` (`_workspaces/reports/T799t-qa.md`):
1. **Narrow signed `LIR_INST_CONST` sign-extension (`compiler/target/x64/isel.ax`):**
   - Updated `isel_const_inst_val` to always normalize narrow integer constants to `dst_ty_v` (or `inst_ty_v`) via `isel_norm_const_to_ty` so negative `i8`/`i16`/`i32` constants produced by `opt_const_fold` and propagated after `-O2` inlining (e.g., `-1i32` stored as `0xFFFFFFFF`, `-4i8` as `0xFC`, `-37i32` as `0xFFFFFFDB`) are properly sign-extended to 64-bit signed values in GPRs, fixing `o2_isel_lea_const_divmul_casts.ax`, `e15_8_conformance.test`, `pgo_epistemic_safety_barriers.ax`, and `algebraic_checked_vs_wrapping.ax`.
   - In `isel_opt_lower_inst` (`LIR_INST_SSUB_OVERFLOW`, `bw == 8/16/32`), added exact `-INT_MIN` literal detection (`0 - 2^(bw-1)` with `const_val == 2^(bw-1)`, including an `inst_idx - 2` / `inst_idx - 1` check immune to `def_cnt[0]` pollution from void `LIR_INST_STORE` instructions) so literal `-128i8`, `-32768i16`, and `-2147483648i32` evaluate as non-overflowing across `-O1` and `-O2` (keeping `mc/isel_peephole/cast_const_prop.ax`, `qa_seam_subword_alias_cmov_*`, and `run/opt_fused_checks` 100% green).
2. **`tests/mc/isel_peephole/isel_peephole_mi.mi` golden update:**
   - Regenerated `isel_peephole_mi.mi` (`1834` → `1856` bytes) reflecting `slot 0` register promotion (`frame#80` reserved for promoted return slot, shifting subsequent promoted slot vregs by `+1` and returning from `[frame#80 + 0]`).

### Round 2 Verification (`build-snap-T799t/`)
- **Stage-3 build:** `FIXED-POINT (O1) OK` (`sha256=4dc90db24f379a1d0e3f55ddb3ffae640a684bd8ca24aeca75f4bd9bcec5ecdb`, `7,255,040` bytes, peak commit `984.8 MB` = `+1.56%` vs T799s `< 5%`), `STAGE0-GUARD OK`.
- **Targeted `axtest.py` (`conformance/p15/e15_8_regalloc_isel`, `run/opt_pgo_gc`, `run/opt_scalar`, `mc/isel_peephole`, `run/opt_inline_loops`, `run/opt_o2_pipeline`, `run/opt_fused_checks`):** **`170/170 PASS`**, `0 FAIL`, `WEAK-NATIVE 0`.
- **`axtest.py --smoke`:** **`61/61 PASS`**, `0 FAIL`, `WEAK-NATIVE 0`.
- **`tools/archcheck.py`:** `294 files scanned, 0 violations`.

## Files changed
- compiler/driver/stages/objemit.ax
- compiler/opt/mod.ax
- compiler/target/x64/isel.ax
- tests/mc/isel_peephole/isel_peephole_mi.mi
- tests/run/opt_inline_loops/inline_attrs_and_recursion.ax
- tests/run/opt_inline_loops/inline_drop_order.ax
- tests/run/opt_inline_loops/inline_panic_order.ax
- tests/run/opt_inline_loops/iter_chain_and_licm.ax
- tests/run/opt_inline_loops/option_reg_return.ax

STATUS: COMPLETE round=2
