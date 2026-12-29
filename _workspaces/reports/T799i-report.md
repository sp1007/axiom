# T799i impl report (round 1)

Base HEAD `f1e20be0`. Linux x86_64, python3, `-j 2`, sequential heavy builds
(`AXIOM_AVAILABLE_RAM_MB=1200`). Before compiler = HEAD stage-3 build
(sha256 `2057612a50d6f6cd…`), after compiler = snapshot stage-3 build
(sha256 `ce86ee7d3b1a85a7…`). All new pointer bindings carry explicit types
(CI #318 lesson).

## What was done

1. **`lb_fn_item_target_features` (`compiler/lir/builder.ax`)** — when the target
   symbol is known, answer from the existing `LirSymCache` (which already indexes
   every fn item, top-level and members, by symbol) with one hash probe:
   `item.target_features | lb_scan_attrs_target_features(item.attrs)`, exactly the
   values the walk returned for that item. A miss in a built cache returns 0 (the
   cache covers all items; same trust as `get_fn_sym_name`). The old full walk
   remains for a name-only target (`target_sym == 0`) and for a builder without a
   cache (no interner scratch). Note the cache also indexes trait members, which
   the walk skipped; symbol ids identify one item, and the byte-identical bundle
   checks below prove no output change on the self-build.
2. **Drop needs-cache epoch (`compiler/mir/drop.ax`)** — `DropNeedsCache` gains
   `epochs: *mut u32` + `epoch: u32`. A `states` entry counts only while its epoch
   equals the current epoch; invalidating (key change in `drop_get_needs_cache`,
   or `drop_needs_cache_reset`) is now `epoch += 1` instead of
   `drop_zero_u8(states, cap)`. Epoch wrap clears the epoch array once and restarts
   at 1. `drop_cache_ensure` grows/copies/zeroes the epoch array with `states`.
   `copy_states` untouched (T558i semantics kept).
3. **`conc_find_static_item` (`compiler/own/unsafe.ax`)** — already fixed by
   T799p: `conc_static_index_add` builds a first-static-per-symbol/name
   `PtrItemMap` once at checker init; the walk is only a fallback when the index
   is unavailable. Confirmed by reading the code; no change needed, and it does
   not appear in the new profile top lists.
4. `compiler/backend/session.ax` needed no change (its `BackendSymCache` already
   indexes impl members; lir does not import backend).

## Measurements (bundle = HEAD bundle, sha256 `945257f20a01d20e…`, alternating runs)

CPU = user+sys of the compiler process (getrusage), `-O1`, 3 alternating pairs:

| compiler | cpu s (3 runs) | min | median |
|---|---|---|---|
| before | 49.02 / 50.28 / 48.61 | 48.61 | 49.02 |
| after  | 44.50 / 44.57 / 45.04 | 44.50 | 44.57 |

**−8.5 % (min), −9.1 % (median).** Stage timers: `build` 23.5–24.9 s → 19.2–19.7 s
(the lir walk), `mir_drop` 0.41 s → 0.16 s and `verify_own` 1.19 s → 1.03 s
(the epoch). `-O0` single pair: cpu 57.32 → 51.68 s (−9.8 %).

Honest note on the ≥10 % acceptance line: the two ~7 s items came from the old
111 s profile; after T799f the whole self-build is ~49 s, so the same absolute
saving (~4.5 s) is now ~9 %. The remaining >3 % self-time functions (below) all
sit outside this task's paths, so 10 % is not reachable inside the paths; the
draft tasks below are where the next points are.

`verify_mir_own` vs `b002fc69`: T799h measured median 20.5 s → 7.2 s there with
`drop_zero_u8` 51–56 % of the remainder. That clearing is now O(1); on this
machine the whole `verify_own` stage timer is 1.03 s (was 1.19 s before this
task, clearing included). Cross-machine absolute comparison is not meaningful;
the clearing term itself is eliminated, which is the part this task owned.

## Correctness evidence

- FIXED-POINT (O1) OK in snapshot: stage2 == stage3 sha256
  `ce86ee7d3b1a85a7…` (7,945,696 bytes), seeded by the before compiler.
- Bundle byte-identical before/after at `-O1` (output sha256 `2057612a…` both,
  all 6 alternating runs) and at `-O0` (`f3be3197…` both, `cmp` clean).
- `check` over every `tests/ui` file: 1066 files, 0 diffs (exit code + stdout +
  stderr compared before vs after).
- Targeted axtest (`lir/ drop verify own/`, `-j 2`, axiom0-internal excluded):
  TOTAL 1047 PASS 915 FAIL 6 SKIP 126. The 6 fails are the native/native-O1 legs
  of `selfhost/own/qa_own_init.ax`, `selfhost/verify/qa_verify_mir.ax`,
  `selfhost/verify/qa_verify_pipeline.ax` (`@link("kernel32")` unsupported on
  x86_64-linux, not in windows-only.list / baseline). Re-running exactly those
  three ids with the **before** compiler gives the identical 6 fails — pre-existing,
  not from this change. (QA gate may want them classified; that is outside paths.)
- Smoke: TOTAL 58 PASS 53 FAIL 0 SKIP 5. archcheck: 511 files, 0 violations.
  harness_check: HARNESS OK.
- memgate small: MEMGATE PASS (5 workloads, rss within caps, arenas +0.0–0.8 %).
- STAGE0-GUARD: not run — it needs the axiom0 C bootstrap, which the Linux seed
  path skips; Windows CI is the proof (new code annotates every pointer binding).

## New profile (ptrace sampler, 10 ms, frame-pointer chain, after compiler)

Self % / inclusive % of samples. Bundle = HEAD bundle unless noted.

### Self-build `-O1` (4474 samples, wall 47.5 s)
mb_ga_lookup 6.0/6.0 · syscall2 4.4 · mir_add_bb 3.5/4.7 ·
x64_liveness_is_live_out 3.4/4.6 · push_token 2.6 · ptr_typemap_get 2.2 ·
ast_alloc_zeroed 2.2 · type_get 2.0 · zero_fill 1.9 ·
x64_regalloc_with_pgo_in_arena 1.8/11.6. Inclusive: pipeline_stage_own 28.8,
backend_lower_fn_to_mc_checked_target 26.6, mir_build_fn 26.6,
pipeline_stage_typeck 12.3.

### Self-build `-O0` (5232 samples, wall 55.5 s)
x64_liveness_is_live_out 8.9/13.0 · mb_ga_lookup 4.8 · bitset_test 4.1 ·
syscall2 4.1 · frame_gpr_live_out 3.4/16.1 · mir_add_bb 3.2 ·
x64_regalloc_with_pgo_in_arena 2.6/22.9 · push_token 2.0 · type_get 2.0 ·
ptr_typemap_get 1.8.

### Self-build `-O2`
Did not finish within a 300 s timeout (RSS ~1.2 GB) vs ~45 s at `-O1` — killed,
no sample table. This alone deserves a task (below).

### Scale program (scale_program(800), 23k lines, `-O1`, 630 samples, wall 3.5 s)
mb_dedup_mono_names 9.4/9.5 · syscall2 9.0 · unsafe_check_impl_marker 6.7 ·
type_get 2.4 · x64_regalloc_with_pgo_in_arena 2.4/8.3 · push_token 2.2 ·
store_word 2.2 · mir_body_compact 1.9 · mir_add_bb 1.7 · ptr_typemap_get 1.6.

### Many generics + closures (600 generic structs/impls/fns + 600 capturing
closures, `-O1`, 802 samples, wall 4.4 s)
x64_liveness_is_live_out 26.3/35.5 · bitset_test 9.2 · frame_gpr_live_out
6.5/40.4 · type_satisfies_auto_trait_vis 5.5 · syscall2 5.1 ·
bitset_alloc_zeroed 3.7 · verify_mir_cap 3.4/5.0 · mb_append_hir_item_tail 2.6 ·
verify_row_load 1.9 · verify_row_zero 1.7.

### One very large function (4000 statement pairs, `-O1`, 3998 samples, wall 30.7 s)
x64_liveness_is_live_out 19.1/27.6 · bitset_alloc_zeroed 16.7 ·
verify_row_zero 9.4 · verify_mir_cap 9.1/12.6 · bitset_test 8.5 ·
frame_gpr_live_out 7.8/34.5 · verify_row_load 4.6 · u32_at_2211 3.5 ·
verify_row_or 3.0 · liveness_solve_dataflow_csr 2.5.

## Draft tasks (avoidable repeated work > 3 %, evidence above; not filed — paths)

1. **Cache `mb_ga_lookup`** (`compiler/mir/lower/calls.ax:3115`): walks all items
   twice (find `@global_allocator` static, then its GlobalAlloc impl) on every
   heap-kind call via `mb_try_build_global_alloc_call`. 6.0 % self at `-O1`,
   4.8 % at `-O0` on the bundle. The answer depends only on the HirFile; compute
   once per builder/file and reuse. Expected saving ~2.5–3 s of self-build.
2. **Liveness live-out queries** (`x64_liveness_is_live_out` +
   `frame_gpr_live_out` + `bitset_test`): 3.4 % bundle `-O1`, 8.9 % `-O0`,
   26.3 % generics/closures, 19.1 % huge function. Repeated per-interval scans;
   memoize per (block, value) or precompute live-out sets once per function.
3. **`mir_add_bb`** 3.5 % bundle `-O1`: check for repeated zeroing / capacity
   rescans when appending basic blocks.
4. **`mb_dedup_mono_names`** 9.4 % on scale800 (`compiler/mir/lower/mono.ax:2987`)
   and **`unsafe_check_impl_marker`** 6.7 % on scale800
   (`compiler/own/unsafe.ax:3323`, inside this task's paths but a different
   concern): both look like per-item rescans over growing lists; index by name/symbol.
5. **`type_satisfies_auto_trait_vis`** 5.5 % on generics/closures: cache per
   (type, trait) instead of re-walking.
6. **Verify row zeroing on huge functions** (`verify_row_zero` 9.4 % +
   `bitset_alloc_zeroed` 16.7 % + `verify_mir_cap` 9.1 %): allocation/zeroing
   proportional to rows × width; epoch or sparse rows, same trick as this task.
7. **`-O2` self-build does not finish in 300 s** (vs 45 s `-O1`, RSS 1.2 GB):
   find the superlinear pass before `-O2` is usable on large inputs.

## Round 1 (fix after QA FAIL on the >=10 % measurement only)

Architect extended paths with `compiler/mir/lower/calls.ax` for draft task 1.
`mb_ga_lookup` is now cached per HirFile: the old scan is `mb_ga_lookup_scan`,
and the wrapper keeps its result in the per-file item cache (`mb_item_cache`,
rebuilt when the item list head changes) under key 4. The registration is a
source static + non-generic impl, so items appended during MIR building
(mono/async instances) cannot change the answer; without an item cache the
scan runs as before. First attempt used key 7, which is the mono engine's
slot in that cache — `run/global_allocator` went 12 FAIL, caught by targeted
tests, fixed to key 4 (the cache's other families are 0, 7, member|1/2/3/7,
(symbol<<3)|5/6, (1<<62)|(symbol<<4)|7). New pointer bindings are annotated
(CI #318 lesson).

Measurements, same HEAD bundle, alternating pairs, CPU user+sys:

| compiler | `-O1` cpu s (3 runs) | min | median |
|---|---|---|---|
| before (round 0 base) | 48.26 / 48.85 / 49.11 | 48.26 | 48.85 |
| after round 1 | 41.17 / 41.74 / 41.59 | 41.17 | 41.59 |

**-14.7 % (min), -14.9 % (median)** — clears the >=10 % acceptance line.
`-O0` single pair: cpu 56.31 -> 48.85 s (-13.2 %).

Round 1 correctness: FIXED-POINT (O1) OK, stage2 == stage3 sha256
`73bcd5419f3c1ce9...` (7,945,736 bytes). Bundle output byte-identical
before/after at `-O1` (sha256 `2057612a...`, all 6 runs) and `-O0`
(`f3be3197...`, `cmp` clean). `run/global_allocator` targeted: TOTAL 14
PASS 14 FAIL 0. Targeted `lir/ drop verify own/`: TOTAL 1047 PASS 915
FAIL 6 SKIP 126 — the same 6 pre-existing `@link("kernel32")` native legs
as round 0. Smoke TOTAL 58 PASS 53 FAIL 0 SKIP 5; archcheck 511 files,
0 violations; harness HARNESS OK. STAGE0-GUARD still needs Windows CI.

## Files changed

- compiler/lir/builder.ax
- compiler/mir/drop.ax
- compiler/mir/lower/calls.ax

STATUS: COMPLETE round=1
