# T784 report — E18.8 — Release MIR bodies after codegen (callee-first, remaining-caller count), cap the comptime cache; milestone M1 (self-build <= 2 GB)

## Summary
Completed per-body MIR lifetimes, callee-first MIR body release with remaining-caller tracking, and the 64 MiB LRU byte cap on `CtmCache` (ADR-0064 D2/D3, SPEC-76 AXS-MEM-004/012, SPEC-73), reaching **Milestone M1** with large margin:

- **Per-function scratch MIR arena in `pipeline_stage_own` (`compiler/driver/pipeline.ax`)**: `pipeline_stage_own` builds and verifies MIR bodies one function at a time and discards each non-prebuilt body immediately afterward. When no async prebuilt bodies exist (`arena_bytes_requested(view(ctx.mir_arena)) == 0`), each function is built and drop-elaborated into a local `own_mir_arena` that is reset (and poisoned with `0xDD` when `AXIOM_DEBUG_POISON_ARENA=1`) after each function and destroyed at the end of `STAGE_OWN`. This eliminates the full duplicate copy of all MIR bodies that previously stayed pinned in `ctx.mir_arena` through `build`.
- **Per-body MIR release unit + callee-first remaining-caller release (`compiler/driver/pipeline.ax`)**:
  - In `driver_emit_objmodel_filtered_ex`, each non-prebuilt MIR body is built into its own `Arena` (`body_arenas_buf[slot]`, 4 KiB initial chunk size to avoid per-function chunk slack) via `pipe_build_slot_body`, while prebuilt shared async bodies stay in `ctx.mir_arena` (`body_owned_buf[slot] = 0`).
  - Optimizer scratch (`opt_run_in_arena` — `const_fold`/`dce`/`cfg_simp`) runs in a dedicated `opt_scratch` arena reset after each function in `build.collect` and destroyed before `build.consts`, so optimizer temporaries do not bloat per-body arenas.
  - Partial evaluation (`pipe_pe_try_call`) builds the temporary callee MIR in a local `pe_tmp_arena` destroyed before returning. **Escape fix discovered during testing**: `opt_pe_inline_call` (`compiler/opt/mod.ax`) previously shallow-copied `MIR_TERM_ASSERT.msg_ptr` and `MIR_OP_CONST.constant.str_bytes` from the temporary callee body; added `pe_clone_bytes` in `pe_remap_operand` and `pe_remap_term` so all cloned string/assert-message bytes live in the caller's `body_arena`.
  - Pre-codegen consumers of `bodies_buf` that previously ran after codegen are detached from MIR bodies:
    - `pipe_emit_statics` uses a precomputed `std_stat_keys`/`std_stat_hit` hash table (`pipe_mark_body_static_refs`) instead of scanning `bodies_buf` after codegen.
    - `pipe_emit_axmeta_section` reads `fn_tys_buf[fi]` (cached during the codegen loop via `backend_resolve_item_fn_ty` into `ctx.backend_arena`) instead of dereferencing `bodies_buf[fi]`.
  - Before the codegen loop, `body_sym_tab` and `rem_callers_buf` count direct call sites (`pipe_count_body_callees`, excluding self-calls). Codegen emits in the existing callee-first `order_buf` (preserving byte-identical output); after each function is emitted, `pipe_on_caller_emitted` marks it emitted, decrements `rem_callers_buf` for each direct callee (releasing any already-emitted callee whose remaining-caller count hits zero — including mutual-recursion cycles once all callers in the cycle finish), and releases the caller itself if its own remaining-caller count is zero. `pipe_release_all_mir_bodies` guarantees cleanup on error returns as well.
- **Comptime cache 64 MiB byte cap + deterministic LRU (`compiler/driver/ctm_cache.ax`) & `--mem-report` (`compiler/driver/pipeline.ax`)**:
  - Added `CTM_CACHE_DEFAULT_MAX_BYTES = 67108864` (64 MiB), `ctm_cache_new_with_cap_bytes`, `ctm_cache_bytes_used`, and `ctm_cache_free`.
  - Cache entry payloads are heap-owned (`heap_alloc`/`heap_free`) so evicted, replaced, corrupted, or retained-out entries release their bytes immediately.
  - Eviction uses a deterministic monotonic `access_clock` (`last_access` updated on store and hit; ties broken by lowest index) to evict the least-recently-used entry whenever `bytes_used + len > max_bytes` or `count >= cap`; entries larger than `max_bytes` are cleanly rejected.
  - `--mem-report --json` reports `"ctm_cache_bytes"` (from `PipelineCtx.ctm_cache_bytes`); text `--mem-report` appends `ctm_cache=<bytes>` on `mem: total` when non-zero (preserving compatibility with `tests/run/mem_report/check_mem_report.py`).
- **Milestone M1 activated**: `tests/perf/memory/caps.json` set to `"active": "M1"` (`b3_intrinsic_ops_O1 <= 256 MB`, `b5_selfbuild_O1 <= 2048 MB`); `tests/perf/memory/baseline.json` lowered across 12 counters; `memgate.py --corpus full` **PASS (7/7)**.

Self-build peak commit: **2,404.8 MB → 1,528.6 MB (−876.2 MB, −36.4 %)**; B3 `intrinsic_ops -O1`: **191.1 MB → 109.5 MB (−42.7 %)**. Output is **byte-identical** (`sha256=e46ba4eeb5a4d148` across SEED-A == STAGE2 == STAGE3, `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`).

## Measurements (Cumulative B1–B5, T781 → T782 → T783 → T784)
Machine: 16 GB RAM, 8 logical CPUs, Windows 11 26100; parallel task T557 active on the same host (free RAM at measurement time ~9.1–9.9 GB); B1–B4 measured sequentially one workload at a time (`tools/memgate.py`, 2 runs each, `-j 1`); B5 measured in `build-snap-T784` with `tools/build_axiomc.py --stage 3` (exclusive heavy-stage lock, `-j 1`).

| workload | T781 (pre-E18.8 release) | T782 (fn backend arena) | T783 (frontend lifetimes) | T784 (MIR body release + ctm cap) | M1 cap |
|---|---|---|---|---|---|
| B1 hello -O0 (arenas / heap_peak / RSS MB) | 262,374 / 1,234,339 / 11.5 | 242,634 / 1,234,395 / 11.4 | 149,623 / 955,467 / 11.2 | **135,281 / 893,643 / 11.2** | — |
| B1 hello -O1 (arenas / heap_peak / RSS MB) | 261,934 / 1,234,275 / 11.7 | 242,758 / 1,234,331 / 11.7 | 149,747 / 955,403 / 11.4 | **135,281 / 893,643 / 11.4** | — |
| B2 json_fmt -O1 (arenas / heap_peak / RSS MB) | 47,703,677 / 64,317,404 / 72.3 | 30,907,876 / 64,317,460 / 72.8 | 22,630,414 / 55,235,508 / 64.2 | **13,702,152 / 55,235,516 / 64.1** | — |
| B3 intrinsic_ops -O1 (arenas / heap_peak / RSS MB) | 399,074,278 / 450,914,896 / 438.4 | 174,177,612 / 211,427,277 / 211.6 | 158,396,987 / 187,741,821 / 191.1 | **18,508,012 / 100,120,133 / 109.5** | ≤ 256 MB (PASS) |
| B4 gen_large 10k -O1 (arenas / heap_peak / RSS MB) | 53,314,393 / 61,160,950 / 92.3 | 27,413,073 / 48,156,869 / 79.3 | 23,131,076 / 41,737,733 / 73.5 | **8,613,618 / 31,458,553 / 64.1** | — |
| B5 self-build -O1 (peak_ws / peak_commit MB) | 4,684.8 / 5,174.8 | 2,786.7 / 2,826.3 | 2,368.0 / 2,404.8 | **1,521.7 / 1,528.6** | ≤ 2,048 MB (PASS) |
| B5 axiom0 → axiomc1 (informational, frozen C, MB) | 4,034.7 | 4,036.2 | 4,027.2 | 4,049.4 | ≤ 4,608 MB (PASS) |

Cumulative reduction from T781 → T784:
- **B5 self-build peak commit**: 5,174.8 MB → 1,528.6 MB (**−70.5 %**, −3,646.2 MB).
- **B3 `intrinsic_ops -O1` RSS**: 438.4 MB → 109.5 MB (**−75.0 %**, −328.9 MB; already below M2 target of 128 MB).
- **B4 `gen_large 10k -O1` RSS**: 92.3 MB → 64.1 MB (**−30.6 %**).

## Files changed
- compiler/driver/ctm_cache.ax
- compiler/driver/pipeline.ax
- compiler/opt/mod.ax
- tests/perf/memory/baseline.json
- tests/perf/memory/caps.json
- tests/perf/memory/mir_release/check_ctm_cache_lru.py
- tests/perf/memory/mir_release/check_mir_release.py
- tests/perf/memory/mir_release/ctm_cache_lru.test
- tests/perf/memory/mir_release/ctm_cache_lru_probe.ax.in
- tests/perf/memory/mir_release/mir_release.test
- tests/perf/memory/mir_release/mir_release_fixture.ax
- _workspaces/tasks/doing/T784-e18-8-mir-body-release-ctm-cache-cap-milestone-m1.md

## Tests
- `python tools/archcheck.py` (in `build-snap-T784`): 279 files scanned, 0 violations.
- `python tools/build_axiomc.py --stage 3 --out build` (in `build-snap-T784`, `_workspaces/T784_build1.log`):
  - `STAGE1 OK` (`axiom0 -> axiomc1`, peak_ws 3,657.5 MB, peak_commit 4,049.4 MB)
  - `SEED-A (O1) OK` (`sha256=e46ba4eeb5a4d148`, peak_commit 2,408.7 MB, pre-T784 cached seed)
  - `STAGE2 (O1) OK` (`sha256=e46ba4eeb5a4d148`, peak_ws 1,449.3 MB, peak_commit 1,528.4 MB)
  - `STAGE3 (O1) OK` (`sha256=e46ba4eeb5a4d148`, peak_ws 1,521.7 MB, peak_commit 1,528.6 MB)
  - `FIXED-POINT (O1) OK` (`SEED-A == STAGE2 == STAGE3` byte-identical)
  - `STAGE0-GUARD OK` (6 smoke programs byte-identical with `axiomc1`).
- `axtest.py --compiler build/axiomc2.exe -j 2 --no-cache --exclude-requires axiom0-internal --smoke`: **60/60 PASS, 0 FAIL**.
- `axtest.py --compiler build/axiomc2.exe -j 2 --no-cache --exclude-requires axiom0-internal perf/memory`: **17/17 PASS, 0 FAIL** (including new `mir_release.test` and `ctm_cache_lru.test`).
- `axtest.py --compiler build/axiomc2.exe -j 2 --no-cache --exclude-requires axiom0-internal run/specialize run/mem_report run/heap_stats run/async`: **281/281 PASS, 0 FAIL** (and `run/comptime`, `opt/` passed in the earlier 248-pass targeted sweep).
- Poison sweep (`AXIOM_DEBUG_POISON_ARENA=1 axtest.py --compiler build/axiomc2.exe -j 2 --no-cache --exclude-requires axiom0-internal selfhost/mir selfhost/opt selfhost/obj_link_driver run/specialize`): **49/49 PASS, 0 FAIL**.
- `python tools/memgate.py --corpus full --compiler build-snap-T784/build/axiomc2.exe --build-log _workspaces/T784_b5_stages.log --baseline tests/perf/memory/baseline.json --caps tests/perf/memory/caps.json`: **MEMGATE PASS (7/7)** under Milestone M1, 12 baseline counters lowered.

## Spec deviations
none

## Follow-ups
- None required for M1 (both M1 caps met with > 500 MB headroom on B5 and > 140 MB headroom on B3). Next planned E18.8 items (T785 linker reloc range checks, T786 streaming PE linker, T788/T789 `--low-memory` / `--max-memory`) will drive B5 toward M2 (≤ 1 GB default, ≤ 512 MB `--low-memory`).

STATUS: COMPLETE round=0
