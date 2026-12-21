# T789 — E18.8: Per-module compilation in `--low-memory` and `build_axiomc.py --low-memory` (self-build <= 512 MB)

## Summary

Implemented per-module (and per-unit for multi-module single-file bundles) compilation under `--low-memory` in `compiler/driver/pipeline.ax`, wired `--low-memory` through `tools/build_axiomc.py` and `tools/bootstrap.py`, and added the 3-module `--low-memory` build test suite in `tests/build/low_memory/`.

### Key changes
- **Per-module / per-unit compilation (`compiler/driver/pipeline.ax`)**:
  - Added `lm_active_fid_lo` / `lm_active_fid_hi` filtering across `pipeline_stage_own`, `pipe_emit_tls_statics`, `pipe_emit_statics`, `pipe_emit_const_exports`, `pipe_emit_axmeta_section` (emitting `SYM_BIND_WEAK` `.axmeta` entries for std statics so multi-object linking deduplicates them), and `driver_emit_objmodel_filtered_ex`.
  - Implemented token-accurate `pipe_extract_module_interface` (replaces non-generic, non-comptime, non-async, non-gen function bodies with `{ loop {} }` while preserving signatures, types, consts, statics, traits, generic definitions, and exact Pass-1 `SymbolId`s).
  - Implemented `pipe_split_single_file_modules` (splits multi-module single files such as `axiomc_bundle.ax` at top-level `module <path>` headers with unique virtual display paths `<display_path>#<idx>`), `pipe_sort_modules_topo` (Kahn's topological sort breaking ties and cycles by ascending canonical `mod_path` per SPEC-27 `AXS-LNK-003`), and `pipe_group_modules_into_units` (1 module = 1 unit for multi-file projects <= 32 modules; consecutive source-byte packing up to `LOW_MEM_UNIT_MAX_BYTES = 650000` for large single-file bundles).
  - Isolated each compilation unit in a child process (`lm_spawn_unit_child` with `AXIOM_LM_UNIT_IDX=<u>` via Win32 `CreateProcessW`, saving/clearing/restoring process-local `AX_FT`/`AX_DT` host table env vars across the spawn) so the OS reclaims 100% of per-unit heap allocations (including `typeck` tables outside T789's paths) between units; the parent frees `lm_arena` before spawning, collects `@link` libraries, streams the resulting `.lm.<u>.obj` files directly into `pe_link_multi_objs_and_libs_to_file_hardened`, and removes all temporary `.lm.*.obj` files.
  - Rolled up child `ws_peak`/`commit_peak` into `MEM_SLOT_BUILD` / `MEM_SLOT_TOTAL` in `pipe_mem_finish` while suppressing child `--mem-report` / `.d` output.
- **Bootstrap & build driver (`tools/build_axiomc.py`, `tools/bootstrap.py`)**:
  - Added `--low-memory` to `tools/build_axiomc.py` and `tools/bootstrap.py`, forwarding `--low-memory` to Stage-2, Stage-3, Seed-A, and Seed-B `axiomc` builds (never Stage-1 `axiom0`).
  - Added `"low_memory": True` to manifest `flags` only when `--low-memory` is enabled (default-mode manifests and caches remain byte-identical), and filtered `--low-memory` seeds out of default-mode auto-seed lookup.
  - Added Win32 Job Object (`PeakJobMemoryUsed` / `PeakProcessMemoryUsed`) accounting in `tools/bootstrap.py` when `low_memory=True` so simultaneous parent + child peak memory is measured accurately.
  - Preserved backwards compatibility with monkeypatched `run_stage_build` callers (`tests/tools/build_axiomc_fallback`) by passing `low_memory=True` only when enabled.
- **3-module build test (`tests/build/low_memory/`)**:
  - Added `fixtures/three_mod/` (`axiom.toml`, `src/math.ax`, `src/fmt.ax`, `src/main.ax`), `check_low_memory_per_module.py`, and `low_memory_per_module.test` covering cross-module calls/structs/consts/private helpers, cross-module COMDAT generic dedup (`pick_max<i64>` instantiated in both `fmt` and `main`), exact UTF-8 stdout (`"Xin chào thế giới\n142\n"`), exit code `42`, determinism across repeated `--low-memory` builds, zero leftover `.lm.*.obj` files, `--mem-report` `peak_rss > 0`, and `AXIOM_DEBUG_POISON_ARENA=1` cleanliness.

## B6 Benchmark: Default vs `--low-memory` Stage-3 Self-Build

Machine load note: measured exclusively (`-j 1`, no other heavy stages running; 8 CPUs, ~8.1–9.1 GB free RAM at each stage start) inside `build-snap-T789/`. In `--low-memory` mode, `Peak Commit (Job Peak)` is Win32 `JOBOBJECT_EXTENDED_LIMIT_INFORMATION.PeakJobMemoryUsed`, capturing the true simultaneous peak across parent + active child process.

| Stage | Default Peak WS | Default Peak Commit | Default Wall | `--low-memory` Peak WS | `--low-memory` Peak Commit (Job Peak) | `--low-memory` Wall | Wall Ratio (`--low-memory` / Default) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Stage-2 (`O1`) | 907.2 MB | 899.9 MB | 443.00s | 302.8 MB | 304.6 MB | 870.82s | 1.97x |
| Stage-3 (`O1`) | 903.3 MB | 899.9 MB | 593.92s | 303.4 MB | 305.2 MB | 774.75s | 1.30x |
| Mean (Stage-2/3) | 905.3 MB | 899.9 MB | 518.46s | 303.1 MB | 304.9 MB | 822.79s | 1.59x |

- **B6 peak cap (<= 512 MB)**: PASS — **303.4 MB WS / 305.2 MB simultaneous Job Commit** (3.0x reduction vs default, > 206 MB headroom).
- **B6 wall cap (<= 2x default)**: PASS — **1.97x** (Stage-2), **1.30x** (Stage-3), **1.59x** mean.
- **Default fixed point**: `FIXED-POINT (O1) OK` — `sha256(axiomc2_O1) == sha256(axiomc3_O1) == ef31c957b61e30dbd049e04415652faa2b4ac7f9b68dd57080cd4aa718454431` (12,589,056 bytes), `STAGE0-GUARD OK`.
- **`--low-memory` fixed point**: `FIXED-POINT (O1) OK` — `sha256(axiomc2_O1) == sha256(axiomc3_O1) == 562cf57f25143c4442a34cf0f53b75994784885ba92af666ea00f1224662de7a` (12,589,056 bytes), `STAGE0-GUARD OK`.

## Tests & Verification

- `python tools/build_axiomc.py --stage 3 --out build --stage0 build/axiom0.exe` (in `build-snap-T789/`): PASS (`FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`).
- `python tools/build_axiomc.py --stage 3 --low-memory --out build_lm --stage0 build/axiom0.exe --seed build/axiomc2.exe` (in `build-snap-T789/`): PASS (`FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`, peak 303.4 MB WS / 305.2 MB Job Commit <= 512 MB).
- `python tools/axtest.py --compiler build/axiomc2.exe -j 1 --no-cache build/low_memory run/low_memory ui/mem_limit perf/memory`: `TOTAL 24 PASS 24 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`.
- `python tools/axtest.py --compiler build/axiomc2.exe -j 1 --no-cache tools/build_axiomc_fallback`: `TOTAL 9 PASS 9 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`.
- `python tools/axtest.py --compiler build/axiomc2.exe --smoke`: `TOTAL 56 PASS 56 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`.
- `python tools/memgate.py --corpus full --root build-snap-T789 --compiler build-snap-T789/build/axiomc2.exe --build-log _workspaces/T789_build3_default.log`: `MEMGATE PASS (7 workload(s))`.
- `python tools/archcheck.py`: `279 files scanned, 0 violations`.
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T789`: PASS (exit 0).
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`.

## Files changed

- compiler/driver/pipeline.ax
- tools/bootstrap.py
- tools/build_axiomc.py
- tests/build/low_memory/check_low_memory_per_module.py
- tests/build/low_memory/low_memory_per_module.test
- tests/build/low_memory/fixtures/three_mod/axiom.toml
- tests/build/low_memory/fixtures/three_mod/src/math.ax
- tests/build/low_memory/fixtures/three_mod/src/fmt.ax
- tests/build/low_memory/fixtures/three_mod/src/main.ax
- tests/smoke.list

## Spec deviations

- **Design decision (subprocess-per-unit isolation)**: `compiler/types/typeck.ax` (outside T789's `paths`/`locks`) retains ~185 MB of `heap_alloc` allocations per invocation that `thir_free` does not release; running 17 units in a single process accumulated ~3.26 GB commit. Spawning one isolated child process per compilation unit (`AXIOM_LM_UNIT_IDX=<u>`) lets the OS reclaim 100% of each unit's heap between units, keeping simultaneous Win32 Job Object peak at 305.2 MB (<= 512 MB) while preserving deterministic fixed-point output and exact observable behavior.
- **Note on default vs `--low-memory` binary SHA-256**: Both modes produce deterministic 12,589,056-byte self-hosted `axiomc` binaries that achieve byte-identical Stage-2 == Stage-3 fixed points and pass `STAGE0-GUARD` byte-identically on all 6 smoke programs; their `.text`/`.rdata` symbol ordering differs between single-object and multi-object linking (expected per ADR-0064 D5 / T789 AC).

## Follow-ups

- Freeing remaining `typeck` heap tables in `compiler/types/typeck.ax` (separate task) would allow single-process per-module compilation without child process spawn overhead, further reducing `--low-memory` wall time.

## Round 1

Fixed QA Round 0 finding **F1** (only finding):
- Added `pool build: build/low_memory/low_memory_per_module.test` (LF line endings verified) to `tests/smoke.list` for the new top-level `tests/build/` test group.
- Refreshed `build-snap-T789/` via `python .claude/skills/axiom-tasks/scripts/taskctl.py snapshot T789` (no compiler source changed; existing `build-snap-T789/build/axiomc2.exe` retained without rebuild).
- Verification:
  - `python build-snap-T789/tools/axtest.py --smoke --check --cache-dir "_workspaces/artifacts/axtest-cache"`: `SMOKE-CHECK worst-case estimate 94 s at -j 2 (bound 1200 s)` / `SMOKE-CHECK OK` (exit 0).
  - `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T789`: re-run after report update (exit 0).
  - `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK` (exit 0).

STATUS: COMPLETE round=1
