# T788 Report — E18.8 `--low-memory` mode and `--max-memory <bytes>` with `AX_DRIVER_MEMORY_LIMIT` (AXS-MEM-007/008)

## Summary

Implemented ADR-0064 D5 and SPEC-76 `AXS-MEM-007` / `AXS-MEM-008`:

1. **`AX_DRIVER_MEMORY_LIMIT` diagnostic (`compiler/diag/code.ax`, `compiler/diag/format.ax`, `compiler/diag/explain/mod.ax`)**:
   - Registered `AX_DRIVER_MEMORY_LIMIT = 343u32` in `compiler/diag/code.ax` with canonical name `"AX_DRIVER_MEMORY_LIMIT"` and default message `"compiler memory limit exceeded"`.
   - Added `diag_buf_push_u64` in `compiler/diag/format.ax` for exact 64-bit byte formatting in diagnostic messages.
   - Added `axiomc explain` encyclopedia entry `40u32` for `AX_DRIVER_MEMORY_LIMIT` (`DRIVER` area, `SPEC-76 AXS-MEM-008`, `ADR-0064 D5`, `INV-DET-001`) in `compiler/diag/explain/mod.ax` and bumped `EXPLAIN_REGISTRY_COUNT` from `40u32` to `41u32`.
2. **CLI options (`compiler/driver/opts.ax`)**:
   - Added `--low-memory` (boolean, forces `jobs = 1u32` per SPEC-23 `MemoryBound`/`LowPower` policy; `--low-memory=<val>` emits usage error exit 2).
   - Added `--max-memory <bytes>` / `--max-memory=<bytes>` with strict positive integer + optional case-insensitive `B`/`K`/`KB`/`KiB`/`M`/`MB`/`MiB`/`G`/`GB`/`GiB` suffix parsing (`driver_parse_memory_bytes`), overflow detection, and `AX_DRIVER_USAGE` (exit 2) on invalid/zero/negative/overflow values.
   - Added `--jobs <N>` / `-j <N>` (`driver_parse_jobs`, `driver_effective_jobs`) with `AX_DRIVER_USAGE` (exit 2) on invalid values; `--low-memory` always pins effective jobs to `1`.
3. **`--max-memory <bytes>` enforcement (`compiler/driver/pipeline.ax`)**:
   - Reads deterministic `heap_peak_bytes` via `heap_stats` (`pipe_heap_peak_bytes`) at every pipeline phase boundary in `pipeline_run_stages`, every 16 functions in the MIR collection and codegen loops of `driver_emit_objmodel_filtered_ex`, and right before writing/linking any output artifact (`.obj`, `.lib`, `.dll`, `.exe`) in `driver_execute_build_into_ctx`.
   - On excess, emits `AX_DRIVER_MEMORY_LIMIT` with structured payload `data.stage`, `data.limit`, and `data.current`, exits with code `1`, and writes no artifact.
4. **`--low-memory` mode (`compiler/driver/pipeline.ax`)**:
   - Pins effective jobs to `1`, uses streaming PE link (T786 `pe_link_*_to_file_hardened`), lowers pipeline arena chunk sizes from 64 KiB to 8 KiB (`LOW_MEM_ARENA_CHUNK = 8192`), and streams MIR compilation in `driver_emit_objmodel_filtered_ex` through a single reusable per-function arena (`low_mem_mir_arena`) instead of retaining all `fn_count` MIR bodies simultaneously.
   - Pass 1 scans each MIR body for reachable `<std>` functions, std statics, and `MIR_LOCAL_CONST` symbols and immediately resets `low_mem_mir_arena`; Pass 2 rebuilds each body on demand, lowers it to x64 MC, emits into `ObjModel`, and immediately resets both `backend_fn_arena` and `low_mem_mir_arena`.
   - Output is **100% byte-identical** to default mode at both `-O0` and `-O1` across B1–B5 (no inliner body omission needed; PE specialization still runs identically on demand).
   - Default mode (`!ctx.low_memory`) is completely unchanged.
5. **Tests (`tests/ui/mem_limit/`, `tests/run/low_memory/`)**:
   - `tests/ui/mem_limit/mem_limit.test` + `check_mem_limit.py`: tests tiny limit (`1024`, `64K`, `--max-memory=64K`), exact `AX_DRIVER_MEMORY_LIMIT` + `data.{stage,limit,current}` + no artifact + exit 1, determinism over 3 runs (human + JSON), mid-pipeline trigger after `source`, generous limits (`256M`, `1G`, `512MB`, `1GiB`) producing byte-identical executables, and `AX_DRIVER_USAGE` (exit 2) for bad values.
   - `tests/run/low_memory/low_memory.test` + `check_low_memory.py`: compiles and runs `hello.ax` (UTF-8 `"Xin chào thế giới"`) and `algo.ax` at `-O0` and `-O1` under default, `--low-memory`, `--low-memory --jobs 4`, and `AXIOM_DEBUG_POISON_ARENA=1`, verifying exact stdout, exit code, and byte-identical binaries.

## B1–B5 Default vs `--low-memory` Measurements (`-j 1`)

Machine load note: All heavy compiles (`build_axiomc.py --stage 3`, B5 default vs `--low-memory`, and `memgate.py --corpus full`) ran standalone (`-j 1`, exclusive heavy-stage lock) on the shared Windows 11 Pro (26100) host (8 logical CPUs, 16 GB RAM; ~7.9–9.3 GB free RAM at stage starts; no other heavy compiler process running concurrently).

| Workload | Mode | Wall (s) | `arenas_bytes` | `heap_peak_bytes` | Peak RSS (MB) | Output byte-identical? |
|---|---|---:|---:|---:|---:|---|
| B1 `hello.ax` `-O0` | default | 0.05 | 134,987 | 885,723 | 12.0 | — |
| B1 `hello.ax` `-O0` | `--low-memory` | 0.05 | 133,867 | 632,203 (-28.6%) | 11.0 (-8.3%) | YES (2,048 B) |
| B1 `hello.ax` `-O1` | default | 0.04 | 134,987 | 887,603 | 11.5 | — |
| B1 `hello.ax` `-O1` | `--low-memory` | 0.04 | 133,867 | 640,427 (-27.8%) | 11.3 (-1.7%) | YES (2,048 B) |
| B2 `examples/json_fmt` `-O1` | default | 1.06 | 13,644,024 | 25,768,943 | 38.6 | — |
| B2 `examples/json_fmt` `-O1` | `--low-memory` | 1.09 | 13,599,771 | 25,306,247 (-1.8%) | 38.2 (-1.0%) | YES (108,544 B) |
| B3 `intrinsic_ops.ax` `-O1` | default | 3.29 | 18,449,196 | 47,959,726 | 59.0 | — |
| B3 `intrinsic_ops.ax` `-O1` | `--low-memory` | 3.71 | 18,428,732 | 34,429,573 (-28.2%) | 40.7 (-31.0%) | YES (1,331,712 B) |
| B4 `gen_large` (10k lines) `-O1` | default | 1.02 | 8,612,923 | 28,253,648 | 60.4 | — |
| B4 `gen_large` (10k lines) `-O1` | `--low-memory` | 0.88 | 8,610,121 | 30,394,894 (+7.6%) | 63.3 (+4.8%) | YES (264,192 B) |
| B5 `axiomc` self-build `-O1` | default | 432.85 | 398,452,615 | 921,966,824 | 904.4 | — |
| B5 `axiomc` self-build `-O1` | `--low-memory` | 413.19 | 397,938,685 | 744,612,176 (-19.2%) | 758.1 (-16.2%) | YES (12,487,680 B) |

Note on B4: `gen_large.ax` has tiny functions whose MIR is smaller than `thir_expr_tables`, and `--low-memory` holds `thir_expr_tables` across Pass 2 to rebuild MIR on demand; on MIR-heavy workloads (B3, B5), `--low-memory` saves 28.2% / 19.2% `heap_peak_bytes` and 31.0% / 16.2% peak RSS while staying well below the `<= 2x` wall-time budget (0.95x on B5, 1.13x on B3). Per-module compilation (T789) will further reduce B4/B5 peak by bounding live HIR/THIR to one module at a time.

## Determinism Proof (3 Runs)

Verified in `tests/ui/mem_limit/check_mem_limit.py`:
- 3 consecutive runs of `axiomc2.exe build --max-memory 64K --json small.ax -o <out>` all exited `1` with no artifact created and emitted identical `(data.stage, data.limit, data.current)` tuples across all 3 runs.
- 3 consecutive runs of `axiomc2.exe build --max-memory=64K small.ax -o <out>` all exited `1` with no artifact created and produced byte-for-byte identical `stderr` output across all 3 runs.

## Explain Registry Verification

- Updated the `EXPLAIN_REGISTRY_COUNT` (`40 -> 41`) probe pins in `tests/run/diag_ux2` and `tests/conformance/p19/e19_4_diagnostics_ai`, and added an explicit `explain_lookup_code("AX_DRIVER_MEMORY_LIMIT", ...)` + deduplication check in `tests/run/diag_ux2/qa_t497_probe.ax.in`.

## Files changed
- compiler/diag/code.ax
- compiler/diag/explain/mod.ax
- compiler/diag/format.ax
- compiler/driver/opts.ax
- compiler/driver/pipeline.ax
- tests/conformance/p19/e19_4_diagnostics_ai/README.md
- tests/conformance/p19/e19_4_diagnostics_ai/e19_4_diagnostics_ai_oracle.py
- tests/conformance/p19/e19_4_diagnostics_ai/e19_4_diagnostics_ai_probe.ax.in
- tests/run/diag_ux2/diag_ux2_oracle.py
- tests/run/diag_ux2/diag_ux2_probe.ax.in
- tests/run/diag_ux2/qa_t497_probe.ax.in
- tests/run/low_memory/check_low_memory.py
- tests/run/low_memory/fixtures/algo.ax
- tests/run/low_memory/fixtures/hello.ax
- tests/run/low_memory/low_memory.test
- tests/ui/mem_limit/check_mem_limit.py
- tests/ui/mem_limit/fixtures/medium.ax
- tests/ui/mem_limit/fixtures/small.ax
- tests/ui/mem_limit/mem_limit.test

## Tests
- `python tools/build_axiomc.py --stage 3 --out build` (in `build-snap-T788/`): **PASS** (`STAGE1 OK`, `SEED-A (O1) OK`, `STAGE2 (O1) OK`, `STAGE3 (O1) OK`, `FIXED-POINT (O1) OK` `sha256=175ee680d49390e91a5c2322452f4873e04ca53dcd70234246c9194670d17081` 12,487,680 bytes, `STAGE0-GUARD OK`).
- `python tools/axtest.py --compiler build/axiomc2.exe ui/mem_limit run/low_memory`: **TOTAL 2 PASS 2 FAIL 0** (`WEAK-NATIVE 0`).
- `python tools/axtest.py --compiler build/axiomc2.exe perf/memory run/mem_report`: **ALL PASS** (`WEAK-NATIVE 0`).
- `python tools/axtest.py --compiler build/axiomc2.exe run/diag_ux2 conformance/p19/e19_4_diagnostics_ai`: **TOTAL 24 PASS 24 FAIL 0** (`WEAK-NATIVE 0`).
- `python tools/axtest.py --compiler build/axiomc2.exe --smoke`: **TOTAL 60 PASS 60 FAIL 0**.
- `python tools/memgate.py --corpus full --root build-snap-T788 --compiler build-snap-T788/build/axiomc2.exe --build-log _workspaces/T788_build3.log`: **MEMGATE PASS (7 workload(s))**.
- `python tools/archcheck.py`: **279 files scanned, 0 violations**.
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T788`: **exit 0**.
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: **HARNESS OK**.

## Spec deviations
none

## Follow-ups
none

STATUS: COMPLETE round=0
