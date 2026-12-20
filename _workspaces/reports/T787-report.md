# T787 Report — E18.8 Compact IR and interning: 32-bit ids, shared strings/types, trimmed buffers (AXS-MEM-011)

## Summary

Implemented ADR-0064 D2/D3 and SPEC-76 `AXS-MEM-011` memory representation and buffer-trimming optimizations across HIR, types, MIR, and the driver pipeline, plus an opt-in `--mem-report` detail breakdown (`AXIOM_MEM_REPORT_DETAIL=1`).

Key results (standalone `-j 1` measurements vs T784 baseline):
- **B3 (`tests/run/numeric/intrinsic_ops.ax`, `-O1`)**: `heap_peak_bytes` reduced from **100,120,133** (95.48 MiB) to **47,959,430** (45.74 MiB) — **-52.10%** (target >= 25%). Peak RSS dropped from **109.4 MB** to **59.0 MB** (-46.1%).
- **B5 (`axiomc2 -> axiomc3`, `-O1`, self-build)**: `heap_peak_bytes` reduced from **1,584,585,749** (1,511.18 MiB) to **915,154,258** (872.76 MiB) — **-42.25%** (target >= 25%). Peak RSS dropped from **1,556.7 MB** (`T787_b5_before.log`; T784 baseline 1,528.6 MB) to **897.8 MB** (-42.3% vs before, -41.3% vs baseline; already below the ADR-0064 final M2 1 GB budget).
- **B2 (`examples/json_fmt/main.ax`, `-O1`)**: `heap_peak_bytes` reduced from **55,235,508** to **25,755,543** (-53.37%), peak RSS from **64.2 MB** to **38.6 MB** (-39.9%).
- **B4 (`tools/gen_large.py --lines 10000 --seed 1`, `-O1`)**: `heap_peak_bytes` reduced from **31,458,553** to **28,253,560** (-10.19%), peak RSS from **64.1 MB** to **60.3 MB** (-5.9%).
- **B1 (`tests/perf/memory/hello.ax`, `-O0` / `-O1`)**: `heap_peak_bytes` reduced from **893,643** to **885,427** (-O0) / **887,307** (-O1), `arenas_bytes` from **135,281** to **134,987**.
- **Output invariance**: Stage-2 == Stage-3 `-O1` fixed point verified (`sha256=f5315b6d3561b5594c84d830f207acb801000640b0dc430ed81d44c41d219a73`, 12,435,456 bytes), Stage-0 guard byte-identical on 6 smoke programs, and byte-identical output verified under `AXIOM_DEBUG_POISON_ARENA=1` and `AXIOM_MEM_REPORT_DETAIL=1`.

## Changes made

1. **Per-structure `--mem-report` detail mode (`compiler/driver/pipeline.ax`)**:
   - Added `AXIOM_MEM_REPORT_DETAIL=1` flag (`pipe_read_mem_report_detail`) and `pipe_mem_detail_capture` at the `build.collect` peak, emitting `mem-detail: <struct> count=<N> sizeof=<B> bytes=<total>` rows for HIR, MIR, THIR, `AxType`, `StrInterner`, arenas, and `OwnStage_max_arena_cap`.
   - Default `--mem-report` output is byte-for-byte unchanged when `AXIOM_MEM_REPORT_DETAIL` is unset or `0`.
   - All recursive HIR traversal pointer locals in `md_count_*` carry explicit `*mut Hir*` type annotations for `axiom0` stage-1 forward-reference compatibility.
2. **Exact-size MIR body compaction & tighter buffer growth (`compiler/mir/mir.ax`, `compiler/driver/pipeline.ax`)**:
   - Added `mir_body_compact_bytes` and `mir_body_compact` in `compiler/mir/mir.ax` to deep-copy a finished `MirBody` into an exact-size per-body arena with `local_cap == local_count`, `bb_cap == bb_count`, and `stmt_cap == stmt_count`, eliminating 100% of MIR capacity slack and >94–99% of abandoned growth / arena chunk slack.
   - Narrowed initial capacities and switched growth from 2x to 1.5x in `mir_add_local`, `mir_add_bb`, and `mir_bb_push_stmt` (`compiler/mir/mir.ax`) to lower peak scratch allocation during construction.
   - Updated `pipe_build_slot_body` (`compiler/driver/pipeline.ax`) to build each non-prebuilt function into a temporary 4 KiB-chunk `raw_arena`, compact it into an exact-size per-body arena, and poison/destroy `raw_arena` immediately. Using 4 KiB initial chunks for `raw_arena` prevents any regression on small workloads (`b1_hello_O0`/`O1`).
3. **Monomorphization worklist scratch reset (`compiler/mir/builder.ax`)**:
   - Added `arena_reset(mut_view(tmp_arena))` per iteration inside `mir_drain_mono_worklist`. Previously `tmp_arena` accumulated every monomorphized MIR body built during the `own` stage, causing a +78 MB spike on B3 (`own` stage `heap_peak` 100.1 MB -> 34.2 MB) and a +880 MB spike on B5 (`own` stage `heap_peak` 1,521.8 MB -> 699.5 MB).
4. **Shared string interning for `HirPath` defining names (`compiler/hir/lower.ax`)**:
   - Interned `HirPath.def_mod` and `HirPath.def_name` into the session `StrInterner` in `lower_path_domain` instead of copying raw bytes into `hir_arena` per `HirPath` occurrence (saves ~3.35 MB of `hir_arena` copies on B5 and ~59 KB on B3).
5. **Struct field ordering (`compiler/hir/hir.ax`, `compiler/types/types.ax`, `compiler/mir/mir.ax`)**:
   - Grouped pointer/64-bit fields ahead of 32-bit and `u8`/`bool` fields in `HirPath`, `HirType`, `HirPat`, `HirExpr`, `HirStmt`, `AxType`, `MirPlace`, `MirConst`, `MirOperand`, `MirRvalue`, `MirStmt`, `MirTerminator`, and `MirBb` for canonical descending-alignment layout. (Note: `axiomc` already aligns/packs these structs identically, so `sizeof` stayed constant while source layout is now explicitly packed.)
6. **Tests & ratcheted baseline (`tests/perf/memory/compact_ir/`, `tests/perf/memory/baseline.json`)**:
   - Added `tests/perf/memory/compact_ir/compact_ir.test` and `check_compact_ir.py` verifying default `--mem-report` cleanliness, `AXIOM_MEM_REPORT_DETAIL=1` zero MIR capacity slack, <5% abandoned/chunk slack, `OwnStage_max_arena_cap < 2 MiB`, `B3 heap_peak < 65 MiB`, and output invariance under `AXIOM_DEBUG_POISON_ARENA=1` at `-O0` and `-O1`.
   - Lowered `tests/perf/memory/baseline.json` via `tools/memgate.py --corpus full --update-baseline` (13 entries lowered). Note on `b5_selfbuild_O1` in `baseline.json`: `corpus.json` takes `max(SEED-A, STAGE2, STAGE3)`, and `SEED-A` runs the pre-T787 cached HEAD seed (`1561.8 MB`), while T787 `STAGE2` and `STAGE3` peaked at **891.2 MB** and **898.4 MB** (`_workspaces/T787_build3.log`); once T787 lands as the new seed, `b5_selfbuild_O1` will ratchet to ~898 MB.

## Top-15 Structure Breakdown (Before vs After)

Measured at `build.collect` peak with `AXIOM_MEM_REPORT_DETAIL=1 --mem-report` (`-O1`, standalone `-j 1`).

### B5 (`axiomc_bundle.ax`, self-build `-O1`)

Logs: `_workspaces/T787_b5_before.log` vs `_workspaces/T787_b5_after_final.log`.

| Rank (Before) | Structure / Pool | Before (count x sizeof) | Before bytes | After (count x sizeof) | After bytes | Delta |
|---:|---|---|---:|---|---:|---:|
| 1 | `MirStmt_cap_slack` | 802,201 x 416 | 333,715,616 | 0 x 416 | 0 | -100.0% |
| 2 | `HirExpr` | 811,970 x 384 | 311,796,480 | 814,738 x 384 | 312,859,392 | +0.3% |
| 3 | `MirArena_abandoned_growth` | 5,918 bodies | 161,516,583 | 5,931 bodies | 1,396,646 | -99.1% |
| 4 | `MirArena_chunk_slack` | 5,918 bodies | 126,029,782 | 5,931 bodies | 6,829,584 | -94.6% |
| 5 | `MirStmt_live` | 293,211 x 416 | 121,975,776 | 294,352 x 416 | 122,450,432 | +0.4% |
| 6 | `MirBb_live` | 216,165 x 488 | 105,488,520 | 216,971 x 488 | 105,881,848 | +0.4% |
| 7 | `MirBb_cap_slack` | 97,131 x 488 | 47,399,928 | 0 x 488 | 0 | -100.0% |
| 8 | `Thir_expr_types` | 2,097,152 x 13 | 27,262,976 | 2,097,152 x 13 | 27,262,976 | 0.0% |
| 9 | `HirStmt` | 156,442 x 88 | 13,766,896 | 157,039 x 88 | 13,819,432 | +0.4% |
| 10 | `MirLocalDecl_live` | 342,402 x 40 | 13,696,080 | 343,663 x 40 | 13,746,520 | +0.4% |
| 11 | `MirOperand_extra` | 149,955 x 88 | 13,196,040 | 150,360 x 88 | 13,231,680 | +0.3% |
| 12 | `HirType` | 89,980 x 144 | 12,957,120 | 90,325 x 144 | 13,006,800 | +0.4% |
| 13 | `Project_arena` | 1 | 12,041,586 | 1 | 11,863,982 | -1.5% |
| 14 | `SourceDb_arena` | 1 | 9,841,014 | 1 | 9,646,947 | -2.0% |
| 15 | `HirItem` | 22,107 x 336 | 7,427,952 | 22,139 x 336 | 7,438,704 | +0.1% |

Aggregate B5 totals:
- `MirArena_total_cap`: 933,514,829 -> 267,921,702 (**-71.3%**)
- `HirArena_total_cap`: 364,011,159 -> 361,586,839 (-0.7%, even with +2,768 new `HirExpr`s from detail code due to `HirPath` interning)
- `own` stage `heap_peak_bytes`: 1,521,818,471 -> 699,466,156 (**-54.0%**)
- Total **`heap_peak_bytes`**: **1,584,585,749 -> 915,154,258 (-42.25%)**
- Total **`peak_rss`**: **1,556.7 MB -> 897.8 MB (-42.3%)**

### B3 (`tests/run/numeric/intrinsic_ops.ax`, `-O1`)

Logs: `_workspaces/T787_b3_before.log` vs `_workspaces/T787_b3_after_final.log`.

| Rank (Before) | Structure / Pool | Before (count x sizeof) | Before bytes | After (count x sizeof) | After bytes | Delta |
|---:|---|---|---:|---|---:|---:|
| 1 | `MirStmt_cap_slack` | 52,533 x 416 | 21,853,728 | 0 x 416 | 0 | -100.0% |
| 2 | `MirArena_abandoned_growth` | 159 bodies | 19,185,808 | 159 bodies | 73,988 | -99.6% |
| 3 | `MirStmt_live` | 37,555 x 416 | 15,622,880 | 37,555 x 416 | 15,622,880 | 0.0% |
| 4 | `HirExpr` | 39,783 x 384 | 15,276,672 | 39,783 x 384 | 15,276,672 | 0.0% |
| 5 | `MirArena_chunk_slack` | 159 bodies | 8,065,069 | 159 bodies | 297,488 | -96.3% |
| 6 | `MirBb_live` | 14,242 x 488 | 6,950,096 | 14,242 x 488 | 6,950,096 | 0.0% |
| 7 | `MirBb_cap_slack` | 5,070 x 488 | 2,474,160 | 0 x 488 | 0 | -100.0% |
| 8 | `MirLocalDecl_live` | 41,739 x 40 | 1,669,560 | 41,739 x 40 | 1,669,560 | 0.0% |
| 9 | `MirLocalDecl_cap_slack` | 22,245 x 40 | 889,800 | 0 x 40 | 0 | -100.0% |
| 10 | `Thir_expr_types` | 65,536 x 13 | 851,968 | 65,536 x 13 | 851,968 | 0.0% |
| 11 | `HirStmt` | 9,110 x 88 | 801,680 | 9,110 x 88 | 801,680 | 0.0% |
| 12 | `AxType` | 4,229 x 168 | 710,472 | 4,229 x 168 | 710,472 | 0.0% |
| 13 | `HirType` | 2,266 x 144 | 326,304 | 2,266 x 144 | 326,304 | 0.0% |
| 14 | `Project_arena` | 1 | 312,097 | 1 | 312,158 | +0.0% |
| 15 | `SourceDb_arena` | 1 | 309,948 | 1 | 309,948 | 0.0% |

Aggregate B3 totals:
- `MirArena_total_cap`: 76,768,181 -> 24,671,092 (**-67.9%**)
- `own` stage `heap_peak_bytes`: 100,120,157 -> 34,235,005 (**-65.8%**)
- Total **`heap_peak_bytes`**: **100,120,133 (T784 baseline) -> 47,959,430 (-52.10%)**
- Total **`peak_rss`**: **109.4 MB (T784 baseline) -> 59.0 MB (-46.1%)**

### Machine load note

All heavy compiles (`build_axiomc.py --stage 3`, B5 detail run, and `memgate.py --corpus full`) ran standalone (`-j 1`, exclusive heavy-stage lock) on the shared Windows 11 host (8 logical CPUs, 16 GB RAM; 9,335–9,444 MB free RAM at stage starts; no other heavy compiler process running concurrently).

## Verification

- `python tools/build_axiomc.py --stage 3 --out build` (inside `build-snap-T787/`): **PASS** (`STAGE1 OK`, `SEED-A (O1) OK`, `STAGE2 (O1) OK` peak 891.2 MB, `STAGE3 (O1) OK` peak 898.4 MB, `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`). Log: `_workspaces/T787_build3.log`.
- `python tools/axtest.py --compiler build/axiomc2.exe perf/memory mem_report` (inside `build-snap-T787/`): **TOTAL 23 PASS 23 FAIL 0**.
- `python tools/axtest.py --compiler build/axiomc2.exe perf/memory/compact_ir` (inside `build-snap-T787/`): **TOTAL 1 PASS 1 FAIL 0**.
- `python tools/axtest.py --compiler build/axiomc2.exe --smoke` (inside `build-snap-T787/`): **TOTAL 60 PASS 60 FAIL 0**.
- `python tools/memgate.py --corpus full --root build-snap-T787 --compiler build-snap-T787/build/axiomc2.exe --build-log _workspaces/T787_build3.log --baseline tests/perf/memory/baseline.json --update-baseline`: **MEMGATE PASS (7 workload(s))**, 13 baseline entries lowered.
- `python tools/archcheck.py`: **279 files scanned, 0 violations**.
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: **HARNESS OK**.
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T787`: verified exit 0.

## Files changed

- compiler/driver/pipeline.ax
- compiler/hir/hir.ax
- compiler/hir/lower.ax
- compiler/mir/builder.ax
- compiler/mir/mir.ax
- compiler/types/types.ax
- tests/perf/memory/baseline.json
- tests/perf/memory/compact_ir/check_compact_ir.py
- tests/perf/memory/compact_ir/compact_ir.test

STATUS: COMPLETE round=0
