# T782 report — E18.8 function-at-a-time backend: per-function arena reset (AXS-MEM-005)

## Summary
`driver_emit_objmodel_filtered_ex` now lowers every function (MIR → LIR → ABI → isel → frame/regalloc → mverify →
encode) into a new per-function arena `PipelineCtx.backend_fn_arena`, which is reset as soon as the function's bytes,
relocations and symbols are appended to the object model, and destroyed after the last function. `backend_arena`
keeps only what outlives one function (constant tables `ctable`, collection buffers, placed slots, the two per-image
helpers, `mv_force`). Debug aid: `AXIOM_DEBUG_POISON_ARENA=1` fills every chunk of the per-function arena with 0xDD
before each reset. Output is byte-identical (the whole compiler: fixed point O1 and O0, plus seed-built A == B).
Self-build peak commit: **5,174.8 MB → 2,826.3 MB (−45 %)**; B3 (`intrinsic_ops`) heap_peak −53 %, RSS 438 → 212 MB.
Baseline lowered (ratchet, 10 numbers) in the change set; memgate PASS.

## Design
- New field `backend_fn_arena: Arena` in `PipelineCtx` (init with `opts_arena_init`, destroyed in
  `pipeline_ctx_free`); counted in the `backend` part of `--mem-report` (it is 0 between functions, so the stage
  samples show the persistent backend memory only).
- `compiler/backend/session.ax`: `backend_read_debug_poison_arena()` (env var, any value except empty/`0`) and
  `backend_fn_arena_reset(a, poison)` (optional 0xDD fill of every chunk's whole capacity, then `arena_reset`, which
  keeps the first chunk for the next function). Kept in the backend module so `compiler/kernel/arena.ax` (lock)
  is untouched; it only reads the public `ArenaChunk` fields.
- After the loop `arena_destroy(backend_fn_arena)` also returns the kept first chunk: without it the 64 KB chunk was
  live during object finishing/link, where hello reaches its heap peak (first measurement: hello heap_peak +5.3 %,
  memgate FAIL; after the destroy: +0.0 %, PASS).
- The env var was chosen over a `--debug` flag: it needs no CLI/opts change (`compiler/driver/opts.ax` is outside
  this task's paths) and it reaches the compiler inside every test harness/bundle run unchanged, which is what the
  "run the selfhost backend groups with poisoning" step needs.

## Allocation audit (everything reachable from the per-function path)
Per-function (moved to `backend_fn_arena`, dead after the function):
- `backend_resolve_item_fn_ty` — synthesized `AxType` + param array (only when the THIR has no fn type); used for
  this function's lowering and `pipe_emit_dll_entry_alias` only.
- `backend_lower_fn_to_mc_checked_hardened` → `lir_lower_ext_opt` (LirBody, blocks, insts, operand arrays),
  `lir_apply_hardening` (in place), `lir_lower_abi_in_arena`, `x64_isel_in_arena` (X64MIBody, MI blocks/insts),
  `x64_frame_lower_in_arena` (slot offsets, regalloc liveness tables), `x64_verify_checked` (no allocation).
  Types interned during lowering (`intern_fn_ty`/`intern_array_ty`/`intern_slice_ty`/`intern_singleton`) are copied
  into the type interner's own arena by `intern_type` (param/field/arg arrays duplicated), so no interned type points
  into the per-function arena.
- `pipe_apply_frame_kind` → `x64_frame_set_kind` (new slot-offset array of this layout).
- `backend_emit_fn_strings_rdata` — symbol map + `.Lstr.<f>.<k>` names; the names go to
  `objmodel_add_symbol_bytes`, which duplicates them into the object model's string arena.
- `driver_emit_build_mi_body_obj` — `bb_offsets`, branch fixups, panic-message prefix strings (bytes are copied into
  `.rdata` with `section_add_bytes`).
- `backend_alloc_anon_fn_sym` (closure symbol names) and the `__ax_main` literal — passed to
  `objmodel_add_symbol_bytes` (copied) and `pipe_append_drectve_export` (copied into the `.drectve` buffer).
- `pipe_fn_section_id_v` — custom section names are duplicated by `objmodel_add_section_bytes`.
- Error path (machine-IR verifier ICE): the name passed to `backend_report_mverify_ice` lives in the per-function
  arena, but the function returns `false` before any reset, and the arena is destroyed only in `pipeline_ctx_free`
  after the diagnostics are flushed.
Persistent (stays in `backend_arena`): section names, `items_buf`/`bodies_buf`/item hash table, trait-member table,
std candidate tables/`host_link`, emission order, `ctable` (`backend_emit_const_tables_ex`), placed slots,
`mv_force`, TLS statics, panic-handler thunk name, the `__ax_redirect_placed_callee` and `__ax_init_placed_fn_slots`
helpers and everything after the loop (statics, export tables).
Object model: `Reloc` holds a `SymbolId` (no pointer), `Section`/`ObjSymbol` names are owned copies, unwind tables
are heap-owned by the model — nothing in it points into the per-function arena.
Not changed (outside the build path, one function or one `.mir` file per run): the `--emit=lir/mi/mc` inspection
emitters in `session.ax`.

## Measurements (B1–B5)
Machine: 16 GB, 8 logical CPUs, Windows 11 26100; other tasks' agents active (T536a build/tests); B1–B4 compiled one
at a time by `tools/memgate.py` (2 runs each). "Before" = `tests/perf/memory/baseline.json` at HEAD (T781, recorded
2026-12-19) and, for B5, the SEED-A stage of the same `build_axiomc.py` run (cached pre-change seed compiler compiling
the same sources).

| workload | arenas before → after | heap_peak before → after | RSS MB before → after |
|---|---|---|---|
| B1 hello -O0 | 262,374 → 242,634 (−7.5 %) | 1,234,339 → 1,234,395 (+0.005 %, +56 B) | 11.5 → 11.4 |
| B1 hello -O1 | 261,934 → 242,758 (−7.3 %) | 1,234,275 → 1,234,331 (+0.005 %, +56 B) | 11.7 → 11.7 |
| B2 json_fmt -O1 | 47,703,677 → 30,907,876 (−35.2 %) | 64,317,404 → 64,317,460 (+0.0 %; peak is before the backend) | 72.3 → 72.8 |
| B3 intrinsic_ops -O1 | 399,074,278 → 174,177,612 (−56.4 %) | 450,914,896 → 211,427,277 (−53.1 %) | 438.4 → 211.6 |
| B4 gen_large 10k -O1 | 53,314,393 → 27,413,073 (−48.6 %) | 61,160,950 → 48,156,869 (−21.3 %) | 92.3 → 79.3 |
| B5 self-build -O1 (peak_ws / peak_commit) | — | — | 4,684.8 / 5,174.8 → 2,786.7 / 2,826.3 |
| B5 axiom0 → axiomc1 (informational, frozen C) | — | — | 4,034.7 → 4,036.2 (unchanged, expected) |

B3 `--mem-report` (new compiler): `backend=19,861` bytes at `build.consts` and at `build.lir_encode` (before T782 the
backend arena held 214.6 MiB at the end of the build); the self-build `backend` arena was 2,247 MiB (51 % of the
arenas, T778 report) and its LIR/MI part is now released per function, which is the 2.35 GB drop of the B5 peak.
B5 (2.83 GB) is not yet at the M1 cap (≤ 2 GB); that needs T783/T784 (MIR/AST release).

Baseline: `python tools/memgate.py --corpus full --compiler <new axiomc_A> --build-log <STAGE1/STAGE2/STAGE3 lines of
T782_build0.log> --update-baseline` → 10 numbers lowered (listed in the diff of `tests/perf/memory/baseline.json`),
MEMGATE PASS (7 workloads). The B5 log contains only the STAGE1/STAGE2/STAGE3 lines because the SEED-A line of a
seeded build is produced by the cached pre-change seed compiler and would re-measure the old code.

## Tests
- New `tests/perf/memory/fn_arena/fn_arena.test` (+ `check_fn_arena.py`, run fixture `many_fns.ax`): builds hello,
  `run/closure/capture_modes`, `run/generic/qa_pair`, `many_fns.ax` and `examples/json_fmt` at -O0 and -O1 with and
  without `AXIOM_DEBUG_POISON_ARENA=1` (20 builds, sha256 equal), runs the executables and checks exit code / stdout;
  then checks that the backend arena growth between `build.consts` and `build.lir_encode` does not depend on the
  number of functions (generated 40 vs 160 functions: 0 vs 0 bytes; before T782 it was the LIR+MI of every function).
  `many_fns.ax` is also an ordinary run test (exit 42, interp + native).
- Fixed point (`build_axiomc.py --stage 3 --opt both`, `_workspaces/T782_build0.log`): FIXED-POINT O1 OK
  (`f4f7c03a…`, seeded B == C) and O0 OK (`44946e8b…`); additionally A (built by the cached *pre-change* seed) ==
  B (built by the new compiler) at both levels, i.e. the new backend emits the whole compiler byte-identically.
  Final code (with the post-loop `arena_destroy`): `build_axiomc.py --stage 2` (`_workspaces/T782_build1.log`)
  A == B `789b34b3…`, STAGE0-GUARD OK (axiomc1 and B byte-identical on 6 smoke programs), B peak_commit 2,826.5 MB.
- Targeted native/run suites with the new axiomc2 (`_workspaces/T782_tests1.log`): run/hardened, closure, generic,
  mem_report, heap_stats, basic, simd/fma_fallback, fn, enum, drop, perf/memory, perf/build_scaling,
  driver/mverify_ice: 620 tests, 619 PASS, 1 FAIL (`perf/build_scaling/build_scaling_o1.test`, pre-existing, see
  below). Final compiler: perf/memory + run/mem_report + run/heap_stats 18/18 PASS.
- memgate small + full (B5 from the build log): PASS, baseline lowered.
- Poisoning on the selfhost backend groups: `AXIOM_DEBUG_POISON_ARENA=1 axtest -j 2 --no-cache selfhost/backend
  selfhost/lir selfhost/isel selfhost/encode selfhost/obj selfhost/abi` (the `selfhost/obj` filter also selects
  `selfhost/obj_link_driver`), run with the first-round axiomc2, which differs from the final code only by the
  post-loop destroy (`_workspaces/T782_selfhost_poison.log`): 45 tests, 43 PASS, 2 FAIL. Both failures are
  `selfhost/obj_link_driver/qa_obj_link_driver_diff.ax` [native, native-O1], exit 142, case 4 (the
  `tests/modules/hello` package, exe written to disk). That run overlapped a heavy `build_axiomc.py` stage on the
  same machine.
  I checked whether poisoning caused it:
  (a) The bundle compiled with poisoning and the bundle compiled without it have 0 differing bytes.
  (b) The bundle executable passes with and without `AXIOM_DEBUG_POISON_ARENA` at runtime.
  (c) The same compiler and the pre-change seed both pass the test without poisoning (2/2 each).
  (d) The poisoned axtest re-run on a quieter machine passes 2/2 (`_workspaces/T782_selfhost_poison_rerun.log`).
  So poisoning did not cause the two failures; most likely the concurrent build interfered. QA should watch this
  test in the gate.
- `tests/modules/hello` built from the CLI with and without poisoning: identical executables, exit 42.

## Spec deviations / questions
- B5 measured value is the max of STAGE2/STAGE3 of the O1 chain (both built by post-change compilers).
- `perf/build_scaling/build_scaling_o1.test` fails in the snapshot for both the new compiler (ratio 5.49 > 5.00) and the
  cached pre-change seed `axiomc2_O1_932a752359b70183.exe` (ratio 5.53) on this loaded machine: pre-existing / load
  dependent, not caused by T782 (the new compiler is slightly faster: lir 1.164 s vs 1.228 s at 600 units).

## Files changed
- compiler/backend/session.ax
- compiler/driver/pipeline.ax
- tests/perf/memory/baseline.json
- tests/perf/memory/fn_arena/check_fn_arena.py
- tests/perf/memory/fn_arena/fn_arena.test
- tests/perf/memory/fn_arena/many_fns.ax
- _workspaces/tasks/doing/T782-e18-8-backend-per-function-arena-reset.md

STATUS: COMPLETE round=0
