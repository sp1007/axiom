# T783 report — E18.8 phase lifetimes: audit and release token/parse/resolve/THIR arenas after their last consumer (AXS-MEM-004)

## Summary
Completed the front-end phase-lifetime audit (ADR-0064 D3, SPEC-76 AXS-MEM-004) and committed the full lifetime table in `compiler/README.md` (§5 "Memory Lifetimes"). On the default `build`/`check`/`run` paths, each front-end arena and phase table is now released immediately after its last consumer, with `AXIOM_DEBUG_POISON_ARENA=1` (reusing T782's switch) filling every released chunk with `0xDD` before freeing:
- **`PipeTokCache`** (`pipeline_stage_source`): already freed at end of `STAGE_SOURCE`; now poisons `tc.arena` when `debug_poison_arenas` is set.
- **Non-main `LexResult` (`f_lex`)**: already freed per file in `pipeline_stage_parse`; now poisons `f_lex.arena` when `debug_poison_arenas` is set.
- **Main `ctx.lex_res`**: released at end of `STAGE_PARSE` (`pipe_release_lex_result`).
- **`ctx.resolve_arena`**: destroyed at end of `STAGE_RESOLVE` (`pipe_poison_and_destroy_arena`).
- **`ctx.parse_arena` + `ctx.ast` + AST-keyed `ctx.rmap` maps (`node_map`, `module_access_nodes`, `extern_nodes`)**: released at end of `STAGE_HIR` (`pipe_release_parse_and_resolve_maps` + `resolve_map_release_node_maps`), keeping `ctx.rmap.naming_ctx` alive for backend symbol demangling (`pipe_format_demangled_sym`).
  - **Escape fix discovered during audit**: `compiler/hir/hir.ax` previously shallow-copied `Token.str_ptr` (`hir_copy_token`, pointing into `parse_arena` string/float literal bytes) and `AstDottedName.segments` (`hir_copy_dotted`, pointing into `parse_arena` `StrId` arrays) into HIR nodes. Added `hir_clone_token` and `hir_clone_dotted` to deep-copy both into `hir_arena` during `compiler/hir/lower.ax`, leaving zero pointers from HIR into `parse_arena`.
- **Expression/pattern/param THIR side tables** (`expr_types`, `pat_types`, `expr_variants`, `pat_variants`, `expr_methods`, `param_types`, `expr_substs`, `pat_substs`, `expr_try_info`, `tf_allowed_spans`): released via `thir_release_expr_tables` right after `build.collect` finishes in single-pass builds (`filter_fid_v == 0`), keeping `thir.interner`, `item_types`, `symbol_types`, `symbol_consts`, `item_target_features`, and `session_target_features` alive for `build.consts`/`build.lir_encode`/`build.obj_final`.
- **`PipelineCtx.keep_frontend_arenas`**: defaults to `false` on `build`/`check`/`run`; explicitly enabled only in `driver_execute_inspect_ctx` (so `inspect --emit=tokens|ast|resolved|hir|thir` retains the front-end structures). Tooling commands (`fmt`, `lsp`, `doc`, `refactor`, `query`) use standalone engines and do not share `PipelineCtx`.

Output is **byte-identical** (`sha256=0ed53475ca4b39b4` across SEED-A == STAGE2 == STAGE3, `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`), and all 60 tests across the selfhost front-end/driver groups pass under `AXIOM_DEBUG_POISON_ARENA=1`.
Self-build peak commit: **2,826.3 MB → 2,404.8 MB (−421.5 MB, −14.9 %)**; B1–B5 all lowered (14 baseline numbers updated in `tests/perf/memory/baseline.json`); `memgate.py --corpus full` **PASS (7/7)**.

## Measurements (B1–B5)
Machine: 16 GB RAM, 8 logical CPUs, Windows 11 26100; parallel task T563 active on the same host (free RAM at measurement time ~7.0–9.7 GB); B1–B4 measured sequentially one workload at a time (`tools/memgate.py`, 2 runs each); B5 measured in `build-snap-T783` with `tools/build_axiomc.py --stage 3` (exclusive heavy-stage lock, `-j 1`). "Before" = `tests/perf/memory/baseline.json` at HEAD (T782).

| workload | arenas before → after | heap_peak before → after | RSS MB before → after |
|---|---|---|---|
| B1 hello -O0 | 242,634 → 149,623 (−38.3 %) | 1,234,339 → 955,467 (−22.6 %) | 11.5 → 11.2 (−2.6 %) |
| B1 hello -O1 | 242,758 → 149,747 (−38.3 %) | 1,234,275 → 955,403 (−22.6 %) | 11.7 → 11.4 (−2.6 %) |
| B2 json_fmt -O1 | 30,907,876 → 22,630,414 (−26.8 %) | 64,317,404 → 55,235,508 (−14.1 %) | 72.3 → 64.2 (−11.2 %) |
| B3 intrinsic_ops -O1 | 174,177,612 → 158,396,987 (−9.1 %) | 211,427,277 → 187,741,821 (−11.2 %) | 211.6 → 191.1 (−9.7 %) |
| B4 gen_large 10k -O1 | 27,413,073 → 23,131,076 (−15.6 %) | 48,156,869 → 41,737,733 (−13.3 %) | 79.3 → 73.5 (−7.3 %) |
| B5 self-build -O1 (peak_ws / peak_commit) | — | — | 2,786.7 / 2,826.3 → 2,368.0 / 2,404.8 (−14.9 %) |
| B5 axiom0 → axiomc1 (informational, frozen C) | — | — | 4,014.4 → 4,027.2 (unchanged, cap 4,608 MB) |

Per-stage `arenas` drop verified by `tests/perf/memory/phase_lifetimes/phase_lifetimes.test`: `lex == 0` at `parse` and all later stages, `resolve == 0` at `resolve` and all later stages, `parse == 0` at `hir` and all later stages, and `heap_live` drops between `build.collect` and `build.consts` when `thir_release_expr_tables` frees the expression/pattern/param THIR maps.

## Files changed
- compiler/README.md
- compiler/driver/pipeline.ax
- compiler/hir/hir.ax
- compiler/hir/lower.ax
- compiler/resolve/symtab.ax
- compiler/types/types.ax
- tests/perf/memory/baseline.json
- tests/perf/memory/phase_lifetimes/check_phase_lifetimes.py
- tests/perf/memory/phase_lifetimes/lifetimes_fixture.ax
- tests/perf/memory/phase_lifetimes/phase_lifetimes.test
- _workspaces/tasks/doing/T783-e18-8-front-end-arena-lifetimes-release-after-hir-typeck.md

## Tests
- `python tools/archcheck.py` (in `build-snap-T783`): 279 files scanned, 0 violations.
- `python tools/build_axiomc.py --stage 3 --out build` (in `build-snap-T783`, `_workspaces/T783_build0.log`):
  - `STAGE1 OK` (`axiom0 -> axiomc1`, peak_commit 4027.2 MB)
  - `SEED-A (O1) OK` (`sha256=0ed53475ca4b39b4`, peak_commit 2828.1 MB, pre-T783 cached seed)
  - `STAGE2 (O1) OK` (`sha256=0ed53475ca4b39b4`, peak_ws 2371.7 MB, peak_commit 2404.6 MB)
  - `STAGE3 (O1) OK` (`sha256=0ed53475ca4b39b4`, peak_ws 2368.0 MB, peak_commit 2404.8 MB)
  - `FIXED-POINT (O1) OK` (SEED-A == STAGE2 == STAGE3 byte-identical)
  - `STAGE0-GUARD OK` (6 smoke programs byte-identical with `axiomc1`).
- `axtest.py --compiler build/axiomc2.exe -j 2 --no-cache --exclude-requires axiom0-internal --smoke`: **60/60 PASS, 0 FAIL**.
- `axtest.py --compiler build/axiomc2.exe -j 2 --no-cache --exclude-requires axiom0-internal perf/memory run/mem_report run/heap_stats run/comptime inspect/`: **112/112 existing PASS**; after fixing `lifetimes_fixture.ax` directives/`pub val`, `perf/memory/phase_lifetimes`: **4/4 PASS, 0 FAIL**.
- Poison run on selfhost front-end/driver groups (`AXIOM_DEBUG_POISON_ARENA=1 axtest.py --compiler build/axiomc2.exe -j 2 --no-cache --exclude-requires axiom0-internal selfhost/lex selfhost/parse selfhost/resolve selfhost/hir selfhost/typeck selfhost/mir selfhost/obj_link_driver`): **60/60 PASS, 0 FAIL**.
- `python tools/memgate.py --corpus full --compiler build-snap-T783/build/axiomc2.exe --build-log _workspaces/T783_b5_stages.log --baseline tests/perf/memory/baseline.json`: **MEMGATE PASS (7/7)**, 14 baseline numbers lowered.

## Spec deviations
none

## Follow-ups
- T784 (already planned): per-body MIR release (`mir_arena` is currently ~140 MB on B3 and the largest remaining arena on B5) and 64 MB LRU cap on `ctm_cache.ax` to reach Milestone M1 (≤ 2 GB self-build).

STATUS: COMPLETE round=0
