# ADR-0064 — Compiler memory budget, phase-scoped arenas, streaming codegen/link and `--low-memory`

Status: accepted (2026-12-17, architect, owner request "compiler memory"). Class: TYPE B (architecture of the
compiler's memory lifetime and of the harness gates) plus one TYPE C item (new driver options `--mem-report`,
`--low-memory`, `--max-memory` and diagnostic `AX_DRIVER_MEMORY_LIMIT`). New owner requirement REQ-OWNER-012.
Revisit: yes — the final budgets (D2) are targets set before the refactor; if T787/T789 measure that a budget is
unreachable without a redesign, the architect re-plans (never relaxes silently; a change of a number needs an ADR
amendment and a ROADMAP change-log line).

## Tóm tắt

Chủ dự án: biên dịch `axiomc` tốn ~5 GB RAM; trình biên dịch phổ biến không dùng nhiều bộ nhớ như vậy (nếu không sẽ
chết trên máy nhỏ/yếu) — đây là **yêu cầu** (REQ-OWNER-012), không phải "nên có".
Đo đạc (2026-12-17, máy 16 GB, Windows 11): `axiom0` (C) → axiomc1: đỉnh 3,6 GB; axiomc tự biên dịch (-O1) ở mọi
stage: 5,1 GB — bản -O0 (45 MB exe) và bản -O1 tự build (12 MB exe) dùng **như nhau**, nên nguyên nhân là kiến trúc
dữ liệu chứ không phải mã kém tối ưu. Chương trình 5.892 dòng: 438 MB; cùng máy, gcc 16.1 `cc1 -O2` cho tệp C 12.794
dòng: 87 MB, clang 22.1 `-O1`: 72 MB. Nguyên nhân: mọi giai đoạn chạy trên toàn chương trình và **không giải phóng gì
cho tới khi kết thúc** (các arena parse/resolve/hir/mir/backend chỉ bị huỷ ở cuối; LIR và machine IR của mọi hàm
nằm trong một `backend_arena` không bao giờ reset); linker giữ 3–4 bản sao toàn bộ ảnh (objmodel → bộ đệm COFF → các
section đã phân tích → bộ đệm PE → ghi file). Một ảnh 300–500 MB sẽ cần vài GB chỉ riêng ở linker.
Quyết định: (1) đặt ngân sách bộ nhớ cụ thể có số liệu đo và cổng hồi quy tự động (ratchet) chạy sớm nhất có thể;
(2) bộ nhớ theo vòng đời giai đoạn — arena của một giai đoạn được giải phóng ngay khi bên tiêu thụ cuối cùng xong;
(3) sinh mã từng hàm (MIR → LIR → MI → mã máy → byte vào object rồi giải phóng); (4) linker ghi ảnh theo luồng từng
section; (5) chế độ `--low-memory` (biên dịch từng module, 1 luồng, đổi tốc độ lấy bộ nhớ) và `--max-memory`;
(6) công cụ build/test chọn số tiến trình song song theo RAM trống. Ngân sách cuối: axiomc tự build ≤ 1 GB (mặc định),
≤ 512 MB (`--low-memory`); hello world ≤ 32 MB; chương trình nhỏ ≤ 64 MB; chương trình 10k dòng ≤ 192 MB.
Kèm theo: linker vá relocation `REL32`/`ADDR32NB` không kiểm tra tràn (trái SPEC-27) → task sửa có kiểm tra và test
ảnh > 2 GiB; stack mặc định của chương trình người dùng giữ 1 MB (giống MSVC), axiomc vẫn build với 64 MB.
13 task T778–T790 (epic E18.8), gắn vào gate T313/T314 (đo + cổng hồi quy), T316 (mốc ≤ 2 GB + linker) và T323.

Sửa đổi 2026-12-24: nâng một lần mốc `arenas_bytes` của `b2_json_fmt_O1` (13644037 → 13979856) cho T651e; chỉ là tạm thời, T799b phải đưa về 13644037 hoặc thấp hơn. T799b (2026-12-29) đã gỡ nâng này: arena dự án (text của mọi tệp std trong std index) được giải phóng sau giai đoạn source, mốc dùng chung trở lại 13644037 và số đo Linux là 11460025.

## Context

### Measurements (all on the shared development machine: 16 GB RAM, 8 logical CPUs, Windows 11 Pro 26100)

Peak = `PROCESS_MEMORY_COUNTERS.PeakWorkingSetSize` / `PeakPagefileUsage` (peak private commit), the numbers
`tools/bootstrap.py` already prints for every stage. Logs: `_workspaces/T557_build0.log`,
`_workspaces/T577_build2.log`, `_workspaces/artifacts_T524_build.log` (three independent snapshots, same shape).

| Compile | Compiler | Output | Peak working set | Peak commit |
|---|---|---|---|---|
| axiomc sources (~368k lines `compiler/` + ~63k lines `std/`, 15 MB) → axiomc1 | axiom0 (C, frozen) | 45 MB exe (-O0) | 3.61–3.63 GB | 3.98–4.02 GB |
| same sources → axiomc_A (-O1) | axiomc1 (axiom0-built, unoptimised) | 12 MB exe | 4.77–5.10 GB | 5.11–5.15 GB |
| same sources → axiomc2 / axiomc3 (-O1) | axiomc_A / axiomc2 (self-built -O1) | 12 MB exe | 4.69–5.10 GB | 5.11–5.15 GB |
| `hello.ax` (`use std.io.println`, 6 lines) -O0 | axiomc2 -O1 | 34 KB | 24.1 MB | 15.4 MB |
| `examples/json_fmt/main.ax` -O1 | axiomc2 -O1 | 107 KB | 72.3 MB | 64.2 MB |
| `tests/run/numeric/intrinsic_ops.ax` (5,892 lines) -O1 / -O0 | axiomc2 -O1 | 1.3 / 2.7 MB | 438 / 469 MB | 435 / 469 MB |
| `bootstrap/axiom0/src/types/typeck.c` preprocessed (12,794 lines) `cc1 -O1` / `-O2` | GCC 16.1.0 (MSYS2) | asm | 65.4 / 86.6 MB | 51.4 / 72.1 MB |
| same TU, `clang -O1 -c` | clang 22.1.4 (MSYS2) | obj | 72.5 MB | 68.0 MB |

Conclusions:
- (a) Stage-1 vs self-built: the unoptimised axiomc1 and the self-built -O1 compilers peak at the **same** 5.1 GB
  commit, so the cost is retained data, not code quality. axiom0 (C) is cheaper (3.6–4.0 GB) only because its C
  structs are denser; it shares the whole-program design.
- (b) Program size: memory grows with the whole program (≈ 12 KB of peak per source line for the compiler build,
  ≈ 75 KB/line for the 5.9k-line generic-heavy test) because nothing is released before the end. GCC and clang need
  ≈ 5–7 KB/line on a TU twice as large. For a 200–500 MB output image the backend and linker dominate: every
  function's LIR and machine IR stays in `backend_arena`, the object model holds all section bytes, the COFF buffer
  copies them, the linker's section list copies them again, and the PE buffer holds the full image before one
  `write` — at least 3–4 × the image size, i.e. 1.5–2 GB of linker memory alone for a 500 MB image, on top of the
  front-end.
- SPEC-20 AXS-SELF-009 (axiomc self-compile < 4 GB) is currently violated (5.1 GB) and was never enforced by a gate.

### Code facts (read 2026-12-17)

- `compiler/driver/pipeline.ax`: whole-program stages `source → lex → parse → resolve → hir → typeck → own → mono →
  build`; the `PipelineCtx` arenas `parse_arena`, `resolve_arena`, `hir_arena`, `mir_arena`, `backend_arena` are
  destroyed only in the context teardown (lines ~1005–1016). The whole compiler has 3 `arena_reset` calls.
- The build phase first collects every MIR body (`bodies_buf`) and constant table, then lowers function by function
  through `backend_lower_fn_to_mc_checked_hardened(mut_view(ctx.backend_arena), …)`; LIR/MI bodies are never
  released, only the emitted bytes are needed afterwards.
- The exe path serialises the object model to a COFF buffer, links it to a PE buffer (`pe_link_*_to_buf`), optionally
  copies it into `out_artifact`, and writes the file (`pe_write_buf_to_path_bytes`).
- `--time-passes` reports time only; SPEC-76 §4 already specifies `peak_arena_bytes` / `peak_mem` fields that were
  never implemented.
- `tools/axtest.py` defaults to `-j min(8, cpus)` regardless of RAM; one selfhost test can need several GB.
- `compiler/link/linker.ax` patches `REL32`/`REL32_1..5`, `ADDR32NB`, `ADDR32`, `SECREL` with `as i32` truncation in
  both relocation loops (~1182–1196 and ~5359); `AX_LINK_RELOC_OUT_OF_RANGE` and `AX_LINK_IMAGE_TOO_LARGE` exist in
  `compiler/diag/code.ax` but are never emitted, contrary to SPEC-27 §relocations (`tasks/0804 §582.69–70`).
- `compiler/link/pe.ax` `PE_DEFAULT_STACK_RESERVE = 0x100000` (1 MB), as decided by ADR-0003 for user programs;
  64 MB is the reserve axiomc itself is built with (`--stack-reserve 67108864`, ADR-0003, SPEC-20 AXS-SELF-009).

## Options

1. **Only buy RAM / raise the budget.** Rejected: contradicts the owner requirement (small machines) and hides the
   scaling problem (large images).
2. **Garbage collector or reference counting for IR.** Rejected: frozen model (no GC, deterministic drop), and IR
   lifetimes are phase-shaped — arenas with explicit phase ends are cheaper and deterministic (REQ-CORE-2698).
3. **Phase-scoped arenas + function-at-a-time backend + streaming link + per-module low-memory mode, measured and
   ratcheted (chosen).** The same structure production compilers use: LLVM's code generator runs its MachineFunction
   pipeline one function at a time, Go's SSA backend compiles functions independently, and C compilers process one
   translation unit at a time; the numbers above show what that buys on this machine.
4. **Rewrite the pipeline around the query engine (SPEC-21) first.** Rejected as a prerequisite: much larger, and the
   memory win does not need it; the per-module mode reuses the E18.6 separate-compilation contract that already exists.

## Decision

### D1 — Owner requirement and metric
REQ-OWNER-012 (tier v1-full): the compiler's peak memory is bounded by the budgets of D2 and checked automatically;
a `--low-memory` mode exists for small machines. The measured quantity is **peak RSS** = `max(PeakWorkingSetSize,
PeakPagefileUsage)` of the compiler process (as `tools/bootstrap.py` computes it), plus a **deterministic** counter,
`heap_peak_bytes` = high-water mark of live bytes requested through the host heap intrinsics (`heap_alloc`,
`heap_realloc`, `heap_free`, which carry sizes), identical on every run for the same compiler and input (T779).
The regression gate uses the deterministic counter with a tight tolerance and RSS with a noise tolerance.

### D2 — Budgets (reference: Windows x64 host, axiomc built -O1, `--jobs 1`)
Rule ids are in SPEC-76 §5a (`AXS-MEM-001..012`).

| Id | Workload (fixed corpus in `tests/perf/memory/`) | Today | M0 (T781) | M1 (T784) | Final M2 (T790) |
|---|---|---|---|---|---|
| B1 | hello world, -O0 and -O1 | 24 MB | no regression | — | ≤ 32 MB |
| B2 | `examples/json_fmt` -O1 | 72 MB | no regression | — | ≤ 64 MB |
| B3 | `tests/run/numeric/intrinsic_ops.ax` (5.9k lines) -O1 | 438 MB | no regression | ≤ 256 MB | ≤ 128 MB |
| B4 | `tools/gen_large.py --lines 10000 --seed 1` -O1 | (T781 measures) | no regression | — | ≤ 192 MB |
| B5 | axiomc self-build (axiomc2 → axiomc3, -O1) default | 5.15 GB | no regression | ≤ 2 GB | ≤ 1 GB |
| B6 | axiomc self-build `--low-memory` | — | — | — | ≤ 512 MB, wall ≤ 2 × default |
| B7 | link of an image with S bytes of sections (streaming) | ≈ 3–4 × S | — | — | ≤ largest input section + 64 MB + symbol/relocation tables |

"No regression" (M0) = the ratchet of D6 against the baseline recorded by T781. M1 restores (and halves) the
SPEC-20 AXS-SELF-009 limit. axiom0 → axiomc1 (frozen C, ROADMAP R3) is exempt: recorded as informational (≤ 4.5 GB
cap so it cannot silently grow further); machines below 8 GB bootstrap from the released seed compiler instead of
axiom0 (trust chain unchanged: DDC, T864).

### D3 — Phase-scoped memory (lifetime rule)
Every arena/buffer belongs to exactly one phase and is released when that phase's last consumer is done:
- token caches and the parse arena after AST → HIR lowering (anything still needed later — spans, names — is copied
  into interned/HIR storage first); resolve tables after typeck; THIR/typeck temporaries after MIR build;
- a function's MIR body after its native code is emitted and no remaining caller needs it for inlining (callee-first
  order, remaining-caller count);
- the backend splits into a persistent arena (constant tables, symbols, object model) and a **per-function arena**
  reset after each function is encoded (LIR, machine IR, frame layout, regalloc data are per-function by construction);
- the comptime cache (`compiler/driver/ctm_cache.ax`) gets a byte cap (default 64 MB, LRU, deterministic results).
A lifetime table "who points into which arena, released when" is kept in `compiler/README.md` (T783) and checked by
review; a pointer into a released arena is an ICE-class bug (the debug build poisons released chunks).

### D4 — Function-at-a-time backend and streaming emission
MIR → opt → LIR → ABI → isel → regalloc → frame → encode runs per function and appends only bytes + relocations +
symbols to the object model, then frees the per-function data (T782). The exe path links from the object model
without serialising a full COFF copy, and the PE linker computes the layout from section sizes, writes headers, then
patches and writes one section (or chunk) at a time to the output file, freeing input section data when written
(T786). The in-memory API (`*_to_buf`) stays for tests and `out_artifact`, implemented on the same streaming writer.
Output bytes are identical to the current path (fixed point + run corpus).

### D5 — `--low-memory`, `--max-memory`, `--mem-report`
- `--mem-report` (T778): after each stage `mem: <stage> arenas=<bytes> heap_live=<bytes> heap_peak=<bytes>
  ws_peak=<MB> commit_peak=<MB>`; with `--time-passes --json` the SPEC-76 §4 fields `peak_arena_bytes` /
  `peak_mem` are filled. Deterministic fields first; OS fields are informational.
- `--low-memory` (T788/T789): `--jobs 1`, streaming link, MIR released at -O1 with inline summaries kept, small arena
  chunks, and per-module compilation (each module compiled to an object with only the interfaces of finished modules
  live, SPEC-27 E18.6 separate compilation) — trades wall time (≤ 2 × default, B6) for memory.
- `--max-memory <bytes>` (T788): when `heap_peak_bytes` exceeds the limit the compiler stops at the next phase
  boundary with `AX_DRIVER_MEMORY_LIMIT` (stage, limit, current) — deterministic, never an OS-level kill.

### D6 — Enforcement (ratchet), early in the order
- T780 (first): memory-aware parallelism in the harness — `axtest`/`taskgate` default `-j` = min(cpus, 8,
  ⌊0.7 × available RAM / per-test reserve⌋) and a memory-token scheduler using each test's recorded peak; heavy
  compiles (`build_axiomc.py`/`bootstrap.py` stages) never run concurrently and wait while available RAM < their last
  recorded peak + 10 % (with a log line, no silent serialisation).
- T778 + T781: `tools/memgate.py` measures the corpus of D2 and the self-build numbers that `build_axiomc.py` already
  prints, stores the baseline in `tests/perf/memory/baseline.json` (tracked) and fails when `heap_peak_bytes` >
  baseline × 1.02, RSS > baseline × 1.15, or a number exceeds the current milestone cap. An improvement must lower the
  baseline in the same accept (ratchet; never raised without an ADR amendment). `taskgate` runs the small corpus (B1–B4)
  for every task touching `compiler/` or `std/`; full runs (Tier 1 and Tier 2) and phase gates include B5.
- Gate wiring: T313 and T314 depend on T778, T780, T781 (the ratchet exists before the next gate closes); T316
  depends on T782–T786 (M1 and the linker items); T323 depends on T790 (final budgets certified).

### D7 — Linker relocation range checks (SPEC-27 conformance)
Every patched field is range-checked before writing: `REL32`/`REL32_1..5` signed 32-bit after the displacement
formula; `ADDR32NB` and `SECREL` unsigned 32-bit; `ADDR32` (absolute, only legal in non-ASLR images) unsigned 32-bit
of the final VA. Overflow emits `AX_LINK_RELOC_OUT_OF_RANGE` (symbol, section, offset, type, value) and no output;
`SizeOfImage` > 2 GiB (the limit for RIP-relative x64 code, SPEC-27) emits `AX_LINK_IMAGE_TOO_LARGE`. Both relocation
loops of `compiler/link/linker.ax` share one checked patch helper (T785). Tests use generated COFF objects with a
large `.bss` (no large files).

### D8 — Default stack reserve for user programs
Kept at **1 MB** (`PE_DEFAULT_STACK_RESERVE = 0x100000`, commit 4 KB), confirming ADR-0003: it is the Windows
toolchain default (MSVC `/STACK` default 1 MB), every thread created without an explicit size inherits it, so a
larger default multiplies address-space reservation per thread; stack probes (ADR-0003) turn overflow into a clean
fault. Programs that need more use `--stack-reserve <bytes>`; axiomc itself keeps 64 MB (its recursive descent over
deep ASTs). No change task; T785 adds a test pinning the default and the override.

## Consequences

- New epic **E18.8 Compiler memory footprint** (ROADMAP P18 section), tasks T778–T790; P18 gate T318 is already done,
  so E18.8 is gated by T313/T314 (D6 items), T316 (M1, linker) and T323 (final).
- SPEC-20 AXS-SELF-009 amended (memory column defers to SPEC-76 §5a; axiom0 row informational); SPEC-76 gains §5a
  (`AXS-MEM-001..012`); `spec/diagnostics.md` gains `AX_DRIVER_MEMORY_LIMIT` (T788).
- `spec/requirements/OWNER.md` and `CATALOG.md` gain REQ-OWNER-012; REQ-LNK-155 covers += T785; REQ-LNK-1060 covers
  += T780; REQ-LNK-3132 covers += T788.
- Tasks that edit `compiler/driver/pipeline.ax` also lock `compiler/driver/stages` (T499m split rule, ADR-0054).
- Byte-identical compiler output is required for every E18.8 task except T789 (separate compilation may change
  symbol order; it has its own fixed point in low-memory mode).
- Risk: phase release exposes latent dangling pointers (AST spans referenced from HIR/diagnostics). Mitigation: poison
  released chunks in debug runs; T783 starts with the lifetime audit before freeing anything.

## Sources
Owner messages 2026-12-17; measurements above; SPEC-20 AXS-SELF-009; SPEC-21; SPEC-23 AXS-PAR-001 (`MemoryBound`
policy); SPEC-27 §relocations (`tasks/0804 §582.69–70`); SPEC-76 §4 (`peak_arena_bytes`); ADR-0003; ADR-0005 §7;
ADR-0054 (monolith split); REQ-CORE-2698, REQ-LNK-155, REQ-LNK-627, REQ-LNK-1060, REQ-LNK-3132.

## Amendment 2026-12-24 — one-time raise of the `b2_json_fmt_O1` arena baseline (T651e)
`b2_json_fmt_O1` `arenas_bytes`: 13644037 -> 13979856 (+2.46 %). No other number of the baseline changes.

Why: `std` at HEAD already stood at +1.97 to +2.00 % of the +2 % limit (D6). T651e adds about 64.5 KB of arenas: the
five host-service declarations in `std/core/host.ax`, and the text of the new `std` files, which the std index keeps in
memory whether or not a program loads them. Moving the process services into modules of their own removed about 84 % of
the growth; a further split cannot remove the rest.

The raise is temporary. T799b (std growth against the memory ratchet) must bring the number back to 13644037 or lower.

Resolution 2026-12-29 (T799b): the project arena is released at the first stage boundary past the source stage
(`pipe_release_project_arena` in `compiler/driver/pipeline.ax`); only the display/module paths, and the disk
paths/texts a dep file or `--low-memory` still needs, are copied into the session arena first. The std index
texts of unloaded std files therefore cost nothing after parsing, and the peak no longer depends on the root
path length. Measured on Linux: `b2_json_fmt_O1` arenas 13748146 -> 11459935 (memgate recording 11460025),
heap_peak 21961188 -> 19247614, output byte-identical. The shared baseline is lowered back to 13644037; the
Linux platform section is lowered to the measured numbers by `--update-baseline`. The shared Windows numbers
are re-recorded on Windows at the next recording; the deterministic arena count there drops by the same
project-arena share.
