# ADR-0072 — Unified `-O2` Optimizer Pipeline and Ordered Connection of Phase 15 Passes

Status: accepted (2027-01-02; task `T798c`, E18.8). Owner: `axiom-architect`.
Change class: TYPE B (architecture clarification & pipeline consolidation; no surface syntax or user-facing rule added — `REQ-OWNER-014`).
Revisit: if connecting Waves 1–4 (`T798h`–`T798n`) pushes `-O1` self-build peak memory above `880 MB` (within `20 MB` of the `900 MB` `T799w` cap) before per-module compilation (`T789`/`T798e`) lands, or if `blur`/`glass` remain above `2.5x` `clang -O2` after `T798n`.

## Tóm tắt

`compiler/opt` có 75.600 dòng mã, nhưng `axiomc -O2` chỉ biên dịch và gọi 5 tệp (`mod.ax`, `const_fold.ax`, `dce.ax`, `cfg_simp.ax`, `optir/mod.ax` — 13.200 dòng); 18 mô-đun của Phase 15 (62.377 dòng) chưa được nối vào `axiomc` vì bộ kiểm thử `T315` chỉ dựng từng mô-đun như chương trình riêng lẻ, trong khi `T799r`/`T799t` viết thêm một bộ pha nhỏ thứ hai trong `mod.ax` để tránh vượt trần bộ nhớ tự biên dịch (`900 MB`, `T799w`, `REQ-OWNER-012`).

1. **Một đường ống `-O2` duy nhất, không song song hai bản cài đặt (D1):** `Verified MIR` giữ vai trò ranh giới duy nhất vào `compiler/lir/builder.ax` (không viết bộ hạ `OptIR → LIR` thứ hai). `-O1` giữ bộ pha nhanh trên `MirBody` (`const_fold`, `dce`, `cfg_simp`). `-O2` chạy một đường ống thống nhất: (1) pha `MirBody` cho IPA/SROA (`sroa`, `inline`, `devirt`, `ipa`), (2) dựng `OptIR` **một lần duy nhất** mỗi hàm trong arena tạm (giải phóng ngay sau khi tái tạo `MirBody`) để chạy các pha dữ liệu/vòng lặp/vector hóa dưới `PassManager`, rồi tái tạo `Verified MIR` một lần duy nhất qua `optir_reconstruct_mir`. Mỗi khi một pha chuẩn của P15 được nối vào `-O2`, bản tạm tương ứng trong `compiler/opt/mod.ax` / `objemit.ax` bị **xóa ngay trong cùng commit**.
2. **Vector hóa hạ trực tiếp xuống `MIR_RVALUE_SIMD` (D5):** `vectorize` và `slp` hiện chỉ ghi siêu dữ liệu (`LoopVecRecord`/`SlpTree`) mà không đổi `orig_stmt`, còn `compiler/lir/vec_lower` chỉ tạo cấu trúc riêng chưa nối vào `isel.ax`. Thay vì nối nhánh LIR song song, `vectorize`/`slp` phát trực tiếp `MIR_RVALUE_SIMD` đã có sẵn đường hạ SSE2/AVX2 trong `compiler/lir/builder.ax` và `compiler/target/x64/isel.ax`.
3. **Thứ tự nối theo từng bước dưới trần bộ nhớ 900 MB (D2–D3):** Do biên dịch toàn bộ 62,4 kLOC một lúc sẽ tăng đỉnh bộ nhớ tự biên dịch thêm ~183 MB (vượt trần 900 MB từ ~837 MB lên ~1020 MB), các mô-đun được tách phụ thuộc bắc cầu thừa và nối theo 8 task tuần tự: `T798h` (`sroa` + struct số thực trong XMM) → `T798i` (`passmgr`/`effects`/`alias`/`bisect` + khung `OptIR` một lần) → `T798j` (`inline`/`devirt`) → `T798k` (`loops`/`bce`) → `T798l` (`scalar`/`memopt`) → `T798m` (`loop_xform`) → `T798n` (`vectorize`/`slp` → `MIR_RVALUE_SIMD`) → `T798o` (`escape`/`ipa`) → `T798p` (`lto`/`pgo`). Tất cả nằm trong `depends` của cổng mở lại `T315a`.
4. **Kiểm chứng bắt buộc mỗi bước (D4):** Mỗi task phải chứng minh pha thật sự chạy và đổi mã trong `axiomc build -O2` qua `--opt-remarks` / bộ đếm, kiểm thử chênh lệch `--interp` với `-O2` bằng `fuzz_native.py`, báo cáo số đo trước/sau trên `tools/bench/vs_c` và `_workspaces/reports/ui-speed/` (`blur`, `glass`), giữ trần `T799v`/`T799w`, và xóa dòng tương ứng khỏi `tools/reachcheck.allow`.

---

## Context

### 1. Measured state of `compiler/opt` and `axiomc` (2027-01-01 / 2027-01-02)

Static reachability from `compiler/obj_link_driver/main.ax` (`tools/reachcheck.py`, `_workspaces/reports/unreachable-modules/2027-01-01.txt`) and codebase inspection establish the following facts:

- **Reached in `axiomc` (`compiler/opt`):** 5 files, `13,477` lines — `mod.ax` (`3,654L`), `const_fold.ax` (`3,390L`), `dce.ax` (`455L`), `cfg_simp.ax` (`739L`), and `optir/mod.ax` (`5,239L`, imported by `compiler/driver/stages/inspect.ax` only).
- **Unreached in `axiomc` (`compiler/opt`):** 18 files, `62,377` lines — `alias`, `bce`, `bisect`, `devirt`, `effects`, `escape`, `inline`, `ipa`, `loop_xform`, `loops`, `lto`, `memopt`, `passmgr`, `pgo`, `scalar`, `slp`, `sroa`, `vectorize`. All 18 were built and tested only as standalone programs during `P15`, so `T315` passed while `axiomc build -O2` never executed any of them.
- **Duplicate `-O2` passes created in `T799r` / `T799t`:** Because bundling ~62 kLOC of P15 modules risked the self-build memory cap, `T799r` and `T799t` added a second, smaller set of MIR passes inside `compiler/opt/mod.ax` and `compiler/driver/stages/objemit.ax` (`pipe_o2_inline_calls`, `opt_pe_inline_call`, `opt_o2_devirt_closure_calls`, `o2_fold_const_div_overflows`, `o2_fold_const_asserts`, `o2_local_cse_and_copy_prop`, `o2_prop_lt_guards`, `o2_prop_unsigned_bounds`, `o2_licm_mir`, `o2_fold_ref_deref`, `o2_fuse_agg_copy`, `o2_thread_enum_switch`).
- **IR lowering reality:**
  - `compiler/lir/builder.ax` (`10,068L`) lowers **exclusively** from `MirBody` (`13` `MirBody` signatures, `0` `OptBody` references).
  - `compiler/opt/optir/mod.ax` (`5,239L`) reconstructs `MirBody` via `optir_reconstruct_mir` by re-emitting `OptInst.orig_stmt` and `OptTerminator.orig_term` (dropping deleted `OPT_INST_NOP` instructions). All dataflow P15 passes (`scalar`, `memopt`, `escape`, `loops`, `bce`, `loop_xform`) mutate `orig_stmt`/`orig_term` in lockstep, while IPA/SROA passes (`sroa`, `inline`, `devirt`, `ipa`) already mutate `MirBody` directly (`sroa_transform_mir`, `devirt_rewrite_*_in_mir`, `ipa_lower_self_tail_recursion_in_mir`).
  - **Critical code-inspection findings on `vectorize`, `slp`, and `pgo`:**
    - `compiler/opt/vectorize/mod.ax` (`3,683L`) and `compiler/opt/slp/mod.ax` (`2,904L`) perform legality/cost analysis and record `LoopVecRecord`/`SlpTree` metadata, **but do not rewrite `orig_stmt` to `MIR_RVALUE_SIMD`**; `loop_vec_optimize_mir_body` calls `optir_reconstruct_mir` and emits the original scalar loop unchanged.
    - `compiler/lir/vec_lower/mod.ax` (`1,283L`, unreached under `T798f`) lowers `LoopVecRecord`/`SlpTree` into a standalone `LirVecBody` struct (`LIR_INST_VLOAD = 64`) that is not `compiler/lir/lir.ax`'s `LirBody` and has no consumer in `compiler/target/x64/isel.ax`.
    - Meanwhile, `compiler/mir/mir.ax` (`73` SIMD mentions), `compiler/lir/builder.ax` (`216` mentions), and `compiler/target/x64/isel.ax` (`487` mentions) **already implement real `MIR_RVALUE_SIMD -> LIR -> x64 SSE2/AVX2` lowering**.
    - `compiler/opt/pgo/mod.ax` (`1,871L`) computes CFG fingerprints and applies hotness weights to `CallGraph`, but `pgo_instrument_body` does not yet insert counter-increment statements into `MirBody`.

### 2. Measured performance, memory, and scaling budgets

| Metric | Measured value | Limit / Target | Source |
|---|---:|---:|---|
| Reached `axiomc` source | `295,636` lines | — | `_workspaces/reports/unreachable-modules/2027-01-01.txt` |
| Self-build `-O1` peak memory (Linux `heap_peak` / projected Win commit) | `870.1 MB` / `~837 MB` | `<= 900 MB` (`REQ-OWNER-012`) | `T799w-report.md` |
| Self-build memory rate (monolithic bundle) | `~2.94 MB / kLOC` | headroom `~63 MB` Win / `~30 MB` `heap_peak` | `870.1 MB / 295.6 kLOC` |
| Connecting all 18 `compiler/opt/*` modules at once (`62,377L`) | `+~183 MB` (`~1,020 MB` total) | **exceeds `900 MB` cap by `~120 MB`** | computed from `2.94 MB/kLOC` |
| Self-build `-O1` stage-2 wall time / binary size | `~74 s` / `7.9–8.5 MB` | `~0.25 s` & `~27 KB` per kLOC | `T799w-report.md`, `T798b-report.md` |
| `-O1` build scaling ratio (`600 / 150` units) | `5.08–5.12` (fixing in `T799v`) | `<= 5.00` | `T799v` |
| `tools/bench/vs_c` geomean (`-O2` vs `gcc -O1` / `gcc -O2`) | `3.09x` / `4.17x` | approach `1.5–2.0x` | `T799t-report.md` |
| `_workspaces/reports/ui-speed/` `blur` (`-O2` vs `clang -O2 -ffp-contract=off`) | `16.0x` (`1,026,673 ns` vs `64,026 ns`) | `<= 2.5x` | `T798b-report.md` |
| `_workspaces/reports/ui-speed/` `glass` (`-O2` vs `clang -O2 -ffp-contract=off`) | `8.5x` (`156,674 ns` vs `18,441 ns`) | `<= 2.5x` | `T798b-report.md` |
| Remaining hot-loop bottlenecks in `blur` / `glass` | `Color` (12B) spilled to stack; 26 cold `axiom_panic` edges; 0 SIMD vector ops | SROA + XMM reg passing + BCE + SIMD | `T798b-report.md`, `T798h` |

### 3. Transitive closure trap in P15 `compiler/opt/*`

Because P15 modules were developed as a stacked monolith, connecting a single module naively pulls in a large transitive closure:

- `sroa` (`4,203L`) imports `escape` (`7,793L`) → `memopt` (`2,912L`) → `alias` (`3,675L`) → `passmgr` (`2,501L`) → `effects` (`1,209L`) = **`22,293L` (~65.5 MB)**, even though `sroa_transform_mir` already takes a nullable `*const EscapeInfo`!
- `inline` (`3,726L`) pulls in `26,019L` (~76.5 MB) for the same reason.
- `bce` (`4,448L`) pulls in `16,788L` (~49.4 MB) (`loops`, `alias`, `passmgr`, `effects`).

Decoupling optional cross-module pointers (e.g., passing `*const EscapeInfo` as an opaque/optional summary or interface until `escape` is connected) and trimming standalone test-only formatters/duplicates cuts Wave 1–2 memory cost by more than 3×.

---

## Options

### Option A — Replace `mod.ax` with `MIR -> OptIR -> LIR` and wire all 18 P15 modules at once
- **Pros:** Matches the original `SPEC-70` diagram literally.
- **Cons:**
  1. Immediately blows the `900 MB` self-build memory cap (`~1,020 MB`, violating `REQ-OWNER-012` / `T799w`).
  2. Requires writing a brand-new ~10 kLOC `OptIR -> LIR` lowering duplicating `compiler/lir/builder.ax`.
  3. Still produces **zero** vectorization on `blur`/`glass` because `vectorize`/`slp` do not lower to real `LirBody` instructions.

### Option B — Keep only ad-hoc MIR passes in `compiler/opt/mod.ax` and delete all 18 P15 modules
- **Pros:** Lowest short-term source size and memory footprint.
- **Cons:**
  1. Discards 62 kLOC of verified, conformance-tested SSA/MemorySSA, capability alias, SCEV/BCE, SROA, escape, LTO, and PGO infrastructure (`SPEC-70`–`SPEC-75`).
  2. Intra-block CSE and single-predecessor guard propagation in `mod.ax` cannot close the `blur`/`glass`/`iter_chain`/`bounds_gather`/`matrix` gaps without re-inventing SSA, dominator-tree GVN, SCEV, and capability alias analysis from scratch.
  3. Leaves Phase 15 exit criteria (`E15.1`–`E15.6`) unmet.

### Option C (Chosen) — Single Unified `Verified MIR -> (MIR-native IPA/SROA) -> Single-Entry OptIR -> Verified MIR -> LIR` Pipeline, Connected Incrementally Under the 900 MB Ratchet with Zero Duplication
- **Pros:**
  1. **One pipeline, zero duplicate passes:** `Verified MIR` remains the sole input to `compiler/lir/builder.ax`; `OptBody` is constructed **once** per function at `-O2` (in a per-function scratch arena freed immediately after `optir_reconstruct_mir`) rather than rebuilt N times per pass; each ad-hoc `-O2` helper in `mod.ax`/`objemit.ax` is **deleted in the same commit** its canonical P15 pass connects.
  2. **Fits `REQ-OWNER-012` (`<= 900 MB`) and `T799v` (`<= 5.00` scaling):** `-O1` (self-build tier) never executes `-O2` passes; decoupling unnecessary transitive imports and trimming dead standalone printers keeps each connect wave within the memory ratchet.
  3. **Real SIMD speedups on `blur`/`glass`/`bytes_clear`:** `vectorize` and `slp` lower directly to `MIR_RVALUE_SIMD`, reusing the shipped `MIR -> LIR -> x64 SSE2/AVX2` backend.
  4. **Every wave is independently verified** with `--opt-remarks`/counters in real `axiomc build -O2`, `--interp` vs `-O2` fuzzing, and `vs_c` + `ui-speed` benchmarks.

---

## Decision

### D1 — Single Canonical Pipeline (`-O1` vs `-O2`) and Zero-Duplication Rule

1. **Sole LIR boundary:** `compiler/lir/builder.ax` lowers exclusively from `Verified MIR`. No parallel `OptIR -> LIR` lowering is built (`SPEC-70` §1 amended accordingly).
2. **`-O1` pipeline (fast baseline & self-build tier):** Unchanged — `opt_const_fold` → `opt_dce` → `opt_cfg_simplify` directly on `MirBody`. Preserves `FIXED-POINT (O1)` and `T799v`/`T799w` build budgets.
3. **`-O2` pipeline (single unified optimizing tier):**
   ```text
   Verified MIR
     ├─ Stage 1 (MirBody-native IPA & Aggregate Splitting):
     │    devirt (exact/guarded) → inline (CallGraph SCC) → sroa (deep SROA + RVO/NRVO) → ipa (specialize + @tailcall)
     ├─ Stage 2 (Single-Entry OptIR SSA + MemorySSA, one per-function scratch arena):
     │    optir_build_from_verified_mir (once)
     │    → PassManager + bisect + effects + alias
     │    → scalar (SCCP, InstCombine, GVN/CSE, DCE)
     │    → memopt (Store-to-Load, RLE, DSE, memmove->memcpy)
     │    → loops (LoopSimplify, LCSSA, SCEV) → bce (RangeInfo + BCE)
     │    → loop_xform (LICM, IVSR, peel, unswitch, unroll, iterator fusion)
     │    → escape (Box/closure/buffer stack promotion)
     │    → vectorize + slp (emit MIR_RVALUE_SIMD + scalar epilogue)
     │    → optir_reconstruct_mir (once) → verify_mir (when --verify-mir)
     └─ Stage 3 (Opt-in Whole-Program / Profile modes):
          --lto=thin|full (lto), --pgo-gen / --pgo-use (pgo)
   → Verified MIR → compiler/lir/builder.ax → x64 isel/regalloc/peephole
   ```
4. **Zero-duplication rule:** No optimization exists in two implementations. In the exact commit that connects a canonical P15 pass, its temporary counterpart in `compiler/opt/mod.ax` or `compiler/driver/stages/objemit.ax` MUST be deleted:
   - `T798h` (`sroa`): retires `o2_fuse_agg_copy` and `o2_fold_ref_deref` (where superseded by `sroa`).
   - `T798j` (`inline`, `devirt`): retires `pipe_o2_inline_calls`, `pipe_o2_try_inline_call`, `opt_pe_inline_call`, `opt_o2_devirt_closure_calls`.
   - `T798k` (`loops`, `bce`): retires `o2_prop_lt_guards`, `o2_prop_unsigned_bounds`.
   - `T798l` (`scalar`, `memopt`): retires `o2_local_cse_and_copy_prop`, `o2_fold_const_div_overflows`, `o2_fold_const_asserts`.
   - `T798m` (`loop_xform`): retires `o2_licm_mir`.
   - `o2_thread_enum_switch` in `mod.ax` is folded into `scalar`'s CFG/jump-threading in `T798l` and deleted from `mod.ax`.
   - After `T798m`, `compiler/opt/mod.ax` contains **only** the `-O1` pipeline driver, the `-O2` pipeline orchestrator calling the canonical passes, and `opt_pe_const_propagate` (for `comptime` partial evaluation).

### D2 — Pass-by-Pass Disposition Table (All 23 Files in `compiler/opt/`)

Memory estimates below are for `-O1` self-build source compilation (`~2.94 MB/kLOC` monolithic before trimming, `~1.8–2.2 MB/kLOC` after decoupling and trimming unused standalone formatters/helpers). `-O1` runtime cost is `0%` because `-O2` passes do not execute at `-O1`; `-O2` compile-time target per wave is bounded by `SPEC-76` (`BUDGET-CTIME-001`).

| Module (`compiler/opt/...`) | Lines | Decision | Wave / Task | Expected gain (`vs_c` & `ui-speed`) | Est. self-build mem (raw → trimmed) & `-O2` time cost |
|---|---:|---|---|---|---|
| `mod.ax`, `const_fold.ax`, `dce.ax`, `cfg_simp.ax` | 8,238 | **keep (`-O1` + `-O2` driver); remove ad-hoc `-O2` duplicates** | `T798h`–`T798m` | Shrinks `mod.ax` by `~2,500L` as duplicates retire | `−7 MB` recovered as duplicates are removed |
| `optir/mod.ax` | 5,239 | **already connected; single-entry `-O2` IR** | `T798i` | Enables all `OptIR` passes with 1× build/reconstruct | `0 MB` (already compiled in `axiomc`); `< 8%` `-O2` compile time |
| `sroa/mod.ax` | 4,203 | **connect (Wave 1a)** — decouple optional `escape` import | `T798h` | `blur`/`glass` **−50%+** (`Color` in XMM/regs); `iter_chain`, `enum_match` | `+12 MB → +8 MB`; `< 4%` `-O2` time |
| `effects/mod.ax` | 1,209 | **connect (Wave 1b)** | `T798i` | Prerequisite for `passmgr`/`alias`/`scalar`/`bce`/`licm` | `+3.6 MB → +2.5 MB`; `< 2%` `-O2` time |
| `passmgr/mod.ax` | 2,501 | **connect (Wave 1b)** | `T798i` | Single-entry `-O2` runner, `--opt-remarks`/`--emit=opt-stats`, fail-closed rollback | `+7.4 MB → +5 MB`; `< 2%` `-O2` time |
| `alias/mod.ax` | 3,675 | **connect (Wave 1b)** | `T798i` | Capability `NoAlias` (`mut_view`/`view`) feeding `memopt`, `bce`, `licm`, `vectorize` | `+10.8 MB → +7 MB`; `< 3%` `-O2` time |
| `bisect/mod.ax` | 877 | **connect (Wave 1b)** | `T798i` | `--opt-bisect-limit` deterministic miscompile isolation for all later waves | `+2.6 MB → +2 MB`; `0%` unless flag set |
| `inline/mod.ax` | 3,726 | **connect (Wave 1c)** — replaces `objemit.ax` inliner | `T798j` | Keeps/improves `closure_call` (`<= 1.8x`), `generic_fn` (`<= 3.8x`), `iter_chain`, `blur`/`glass` | `+11 MB → +6 MB` (net after deleting `mod.ax`/`objemit.ax` inliner) |
| `devirt/mod.ax` | 1,305 | **connect (Wave 1c)** — replaces `opt_o2_devirt_closure_calls` | `T798j` | Exact/guarded `dyn Trait` & closure devirtualization | `+3.8 MB → +2 MB` (net after deleting duplicate) |
| `loops/mod.ax` | 4,955 | **connect (Wave 2)** | `T798k` | Canonical loops, `LCSSA`, overflow-faithful `SCEV` for `bce`/`loop_xform`/`vectorize` | `+14.6 MB → +9 MB`; `< 5%` `-O2` time |
| `bce/mod.ax` | 4,448 | **connect (Wave 2)** — replaces `o2_prop_lt_guards`/`o2_prop_unsigned_bounds` | `T798k` | Removes 26 cold panic edges in `blur_line`; `bounds_gather` (`4.6x → <= 2.5x`), `slice_sum` (`3.8x → <= 2.0x`), `sort_insert` | `+13.1 MB → +7 MB` (net after deleting duplicates); `< 5%` `-O2` time |
| `scalar/mod.ax` | 5,997 | **connect (Wave 3a)** — replaces `o2_local_cse_and_copy_prop`/`o2_fold_const_*`/`o2_thread_enum_switch` | `T798l` | Global SSA `SCCP`/`InstCombine`/`GVN`/`CSE`/`DCE` across blocks (`iter_chain`, `hash_map`, `blur`/`glass`) | `+17.6 MB → +10 MB` (net after deleting duplicates); `< 6%` `-O2` time |
| `memopt/mod.ax` | 2,912 | **connect (Wave 3a)** | `T798l` | `MemorySSA` store-to-load forwarding, RLE, DSE, `memmove -> memcpy` (`sort_insert`, `vec_push_index`, `blur`) | `+8.6 MB → +6 MB`; `< 4%` `-O2` time |
| `loop_xform/mod.ax` | 5,123 | **connect (Wave 3b)** — replaces `o2_licm_mir` | `T798m` | `LICM`, IV strength reduction, peeling, unrolling, iterator fusion (`matrix` `6.0x → <= 3.5x`, `iter_chain`, `blur`) | `+15.1 MB → +9 MB` (net after deleting `o2_licm_mir`); `< 5%` `-O2` time |
| `vectorize/mod.ax` | 3,683 | **connect + lower to `MIR_RVALUE_SIMD` (Wave 4)** | `T798n` | **`blur` (`~6x → <= 2.5x` clang `-O2`), `glass` (`~4x → <= 2.5x`), `bytes_clear` (`78x → <= 4x`), `array_sum`/`slice_sum`** | `+10.8 MB → +7 MB`; `< 5%` `-O2` time |
| `slp/mod.ax` | 2,904 | **connect + lower to `MIR_RVALUE_SIMD` (Wave 4)** | `T798n` | Straight-line RGB/RGBA (`Color` 3–4×`f32`) vector packing in `glass` & `blur` | `+8.5 MB → +5 MB`; `< 4%` `-O2` time |
| `escape/mod.ax` | 7,793 | **connect (Wave 5)** — feeds `EscapeInfo` to `sroa` | `T798o` | Stack-promotes non-escaping `Box`/closure/buffer allocations (`BENCH-MEM-001`, `vec_push_index`) | `+22.9 MB → +13 MB`; `< 5%` `-O2` time |
| `ipa/mod.ax` | 2,657 | **connect (Wave 5)** | `T798o` | Call-site constant/closure specialization + `@tailcall` $O(1)$-stack lowering (`fib_calls`, `generic_fn`) | `+7.8 MB → +5 MB`; `< 4%` `-O2` time |
| `lto/mod.ax` | 2,556 | **connect opt-in `--lto=thin\|full` (Wave 6)** | `T798p` | Cross-module inlining, devirt, generic dedup, smaller binaries (`SPEC-75`) | `+7.5 MB → +5 MB`; `0%` unless `--lto` |
| `pgo/mod.ax` | 1,871 | **connect opt-in `--pgo-gen`/`--pgo-use` + real counter emission (Wave 6)** | `T798p` | Profile-guided inline/layout weights (`SPEC-75`) | `+5.5 MB → +4 MB`; `0%` unless `--pgo-*` |

**Memory budget enforcement across Waves 1–6:**
- Current Windows projected commit is `~837 MB` (`~63 MB` below the `900 MB` `T799w` cap); Linux `heap_peak` is `870.1 MB`.
- Waves 1–2 (`T798h`–`T798k`) add `~47 MB` trimmed (`−~10 MB` from deleting `mod.ax`/`objemit.ax` duplicates = `~+37 MB` net), fitting inside the `900 MB` Windows cap.
- Before Waves 3–6 (`T798l`–`T798p`) cross `880 MB` on either Windows commit or Linux `heap_peak`, either dead/redundant helpers in `compiler/opt/*` are trimmed (e.g., removing standalone unit-test drivers and duplicate constant/CFG helpers in `scalar`, `loops`, `escape`) OR per-module/streaming compilation (`T789`/`T798e`) is used so `T799w` (`<= 900 MB`) and `T799v` (`600/150 <= 5.00`) are **never** violated or raised.

### D3 — Execution Order and Task Graph

```text
T798c (this ADR)
  ├── T798h (Wave 1a: SROA + <=16B float structs in XMM)
  └── T798i (Wave 1b: Single-entry OptIR runner, PassManager, Effects, Alias, Bisect)
        └── T798j (Wave 1c: Canonical Inliner & Devirt; depends on T798h, T798i)
              └── T798k (Wave 2: Canonical Loops/SCEV & BCE)
                    └── T798l (Wave 3a: Global Scalar SCCP/GVN/CSE/DCE & MemorySSA MemOpt)
                          └── T798m (Wave 3b: LoopXform — LICM, IVSR, Peel, Unroll, Fusion)
                                └── T798n (Wave 4: Loop & SLP Auto-Vectorization -> MIR_RVALUE_SIMD)
                                      └── T798o (Wave 5: Escape Allocation Promotion & IPA/Tailcall)
                                            └── T798p (Wave 6: Opt-in LTO & PGO with counter emission)
                                                  └── T315a (Reopened P15 Gate — depends on T798h..T798p)
```

All 9 tasks (`T798h` and `T798i`–`T798p`) are added to `depends` of `T315a`. All 18 `compiler/opt/*` entries in `tools/reachcheck.allow` are reassigned from `T798c` to their owning task (`T798h`..`T798p`).

### D4 — Mandatory Verification Contract for Every Connect Task (`T798h`–`T798p`)

Every connect task in Waves 1–6 MUST satisfy all five gates before acceptance:
1. **Real-build proof:** `axiomc build -O2` emits a deterministic remark (`--opt-remarks`) or counter (`--emit=opt-stats`) proving the connected pass executed and transformed IR on a conformance program of its epic. A standalone test that compiles the module by itself is not evidence.
2. **Differential soundness:** `tools/bench/vs_c/fuzz_native.py` runs `--interp` vs `-O0` vs `-O1` vs `-O2` (at least `500` programs; `2,000` for `T798h` and `T798n`) with `0` differences; all safety traps (overflow, bounds, div-by-zero), LIFO `Drop`, `volatile`/`atomic`/`zeroize`/`black_box`, and strict IEEE-754 float semantics (`SPEC-41`) are preserved.
3. **Measured performance:** Before/after table on `tools/bench/vs_c/run.py` and `_workspaces/reports/ui-speed/glass_timed.ax` (`blur`, `glass`); no `vs_c` pair regresses by more than `5%`.
4. **Build time & memory ratchet:** `FIXED-POINT (O1) OK`, `T799v` scaling (`600/150 <= 5.00`), `T799w` peak memory (`<= 900 MB`, `REQ-OWNER-012`), and `axiomc` binary size reported.
5. **Reachability & zero duplication:** Connected module lines removed from `tools/reachcheck.allow` (`python tools/reachcheck.py` exits `0`), and retired duplicate helpers in `compiler/opt/mod.ax`/`objemit.ax` deleted in the same commit.

### D5 — Auto-Vectorization Lowering via `MIR_RVALUE_SIMD`

Instead of wiring the disconnected `LirVecBody` dialect in `compiler/lir/vec_lower/mod.ax`, `T798n` emits vectorized loop bodies and SLP packs directly as `MIR_RVALUE_SIMD` statements during `optir_reconstruct_mir` (with scalar remainder epilogue loops for `N % VF`). This reuses the already-shipped `MIR_RVALUE_SIMD -> compiler/lir/builder.ax -> compiler/target/x64/isel.ax` SSE2/AVX2 lowering path. `T798f` (which owns `compiler/lir/vec_lower/mod.ax`) may reuse `vec_lower`'s cost/legalization tables or delete the duplicate `LirVecBody` struct once `T798n` is complete.

### D6 — Correction of Phase 15 Gate `T315` vs `T315a`

Recorded in `spec/ROADMAP.md` §5 Change log:
- **What `T315` certified:** The 8 P15 canonical specifications (`SPEC-70`–`SPEC-77`), 18 optimizer modules (`62,377` lines), and 193 conformance tests pass when built and executed as standalone test programs; `E15.8` (linear-scan regalloc, x64 isel/peephole) **is** shipped in `axiomc`.
- **What remains open for `T315a`:** Connecting `E15.1`–`E15.6` (`T798h`–`T798p`) into the shipped `axiomc build -O2` pipeline with real-build remarks/counters, retiring the duplicate `mod.ax`/`objemit.ax` `-O2` passes, meeting the `blur`/`glass` and `vs_c` speed targets without violating `REQ-OWNER-012` (`<= 900 MB`), and passing `tools/reachcheck.py` with zero `compiler/opt/*` allowlist entries.

---

## Consequences

- `spec/SPEC-70-optir-ssa-memoryssa.md` §1 (`AXS-OPT-002`) is amended to note `ADR-0072` (single-entry `Verified MIR -> OptIR -> Verified MIR -> LIR`, no separate `OptIR -> LIR` builder).
- `spec/ROADMAP.md` §5 Change log records the `T315` vs `T315a` correction and the 8 new tasks `T798i`–`T798p`.
- `spec/INDEX.md` registers `ADR-0072`.
- `_workspaces/tasks/todo/T798h-e18-8-small-float-structs-in-registers.md` is updated to own `compiler/opt/sroa/mod.ax` under `ADR-0072`.
- `_workspaces/tasks/todo/T315a-p15-gate-again-optimizer.md` gains `T798h` and `T798i`–`T798p` in `depends`.
- `tools/reachcheck.allow` reassigns all 18 `compiler/opt/*` entries from `T798c` to `T798h`–`T798p`.

## Sources
- `spec/SPEC-70-optir-ssa-memoryssa.md` (`AXS-OPT-001..006`, `AXS-OPT-014`)
- `spec/SPEC-71` through `spec/SPEC-77`
- `spec/SPEC-25-pass-contracts-proof-carrying-ir.md`
- `spec/requirements/OWNER.md` (`REQ-OWNER-012`, `REQ-OWNER-014`)
- `_workspaces/reports/unreachable-modules/2027-01-01.txt`
- `_workspaces/reports/ui-speed/README.md`
- `_workspaces/reports/T798b-report.md`, `_workspaces/reports/T799r-report.md`, `_workspaces/reports/T799t-report.md`, `_workspaces/reports/T799w-report.md`, `_workspaces/reports/phase-P15-review.md`
