# T499m report

## Summary

Completed the behaviour-neutral split of `compiler/driver/pipeline.ax` along its existing seams into `compiler/driver/stages/` (ADR-0054 D3), reusing `tools/refactor_equiv.py` (T499h) unchanged:

1. **Verbatim split of `compiler/driver/pipeline.ax` into 4 new modules under `compiler/driver/stages/`**:
   - `compiler/driver/stages/frontend.ax` (3,727 lines; 3,439 verbatim body lines + 288 header/imports): per-stage driver steps (`pipeline_stage_source`, `pipeline_stage_lex`, `pipeline_stage_parse`, `pipeline_stage_resolve`, `pipeline_stage_hir`, `pipeline_stage_typeck`, `pipeline_stage_own`, `pipeline_stage_interp`, `pipeline_run_stages`), std on-demand loading (`PipeSvList`, `PipeStdLits`, `PipeCodeTok*`, `pipe_tc_*`, `pipe_std_resolve_use`, `pipe_add_host_providers`, `pipe_std_on_demand`, `pipe_write_dep_file`, `pipe_apply_target_features`), forbidden-import checks, static masking, inline-asm checks, `spawn` `Send` checks, and async lowering.
   - `compiler/driver/stages/inspect.ax` (786 lines; 678 verbatim body lines + 108 header/imports): diagnostic flushing (`driver_flush_diagnostics`), WLIB diag patching (`patch_wlib_diag_buf`), `--emit`/`inspect` output (`driver_execute_inspect_ctx`), and OptIR file dump (`driver_emit_optir_file`).
   - `compiler/driver/stages/objemit.ax` (4,966 lines; 4,679 verbatim body lines + 287 header/imports): object-model emission helpers — PE specialization (`pipe_pe_*`), exports/DLL-import lowering (`pipe_validate_exports`, `pipe_emit_dll_entry_alias`, `pipe_lower_dll_imports_for_obj`), TLS statics (`pipe_emit_tls_statics`), fixed overlays (`pipe_emit_fixed_overlays`), `.axmeta` metadata emission (`pipe_emit_axmeta_section`), ABI signature formatting (`pipe_format_fn_abi_sig`), std-ref operand visitor (`pipe_visit_body_operands`), and on-demand body builder (`pipe_build_item_body`, `pipe_build_slot_body`).
   - `compiler/driver/stages/build.ax` (4,640 lines; 4,311 verbatim body lines + 329 header/imports): native build/link orchestration (`driver_emit_objmodel_filtered_ex`, `driver_emit_objmodel_filtered`, `driver_emit_objmodel`, `pipe_collect_attr_libs`, `LOW_MEM_*` per-module build, `pipe_extract_module_interface`, `pipe_split_single_file_modules`, `pipe_sort_modules_topo`, `driver_build_low_memory_per_module`, `driver_output_path`, `driver_execute_build_into_ctx`, `pipe_session_has_ice`).
   - `compiler/driver/pipeline.ax` (2,080 lines, down from 15,693 lines): stays the entry module (`PipelineCtx`, `pipeline_ctx_*`, `ptr_from_mut`, `PIPELINE_STR_TABLE`, `format_pass_time`, memory/timing telemetry `pipe_mem_*`/`md_count_*`/`bt_*`/`ot_*`, `driver_execute_inspect`/`check`/`run`/`build_into`/`build`, `driver_run_args`, `flush_buf_to_stdio`, `driver_main`), and re-exports `pipeline_stage_*`, `pipeline_run_stages`, and `driver_flush_diagnostics` via `pub use` so `compiler/driver/mod.ax` and `compiler/obj_link_driver/mod.ax` compile untouched.
   - Zero logic edits, zero diagnostic code/message changes, zero renames; 118 cross-seam symbols gained `pub` visibility modifiers only.
   - Fixed one duplicate `use` pair in `pipeline.ax` (`pipeline_run_stages` and `driver_flush_diagnostics` appeared in both `use` and `pub use` after generation; removed the redundant non-`pub` lines).
   - No edits to `tests/selfhost/bundle_common.py` were needed (`"compiler.driver.pipeline": "compiler.driver.stages."` was already wired).

2. **Line-Move Counts (`git diff --diff-algorithm=histogram --numstat` & file line counts)**:
   - `compiler/driver/pipeline.ax`: **15,693 -> 2,080 lines** (`-13,678` lines removed [13,107 verbatim body lines + unused header/import lines], `+65` lines added [cross-seam `use`/`pub use` lines + `pub` visibility modifiers]; net `-13,613` lines).
   - Added under `compiler/driver/stages/`: **14,119 lines total** (**13,107 verbatim body lines** + 1,012 header/import/`@intrinsic` lines):
     - `compiler/driver/stages/frontend.ax`: 3,727 lines (3,439 body + 288 header/imports)
     - `compiler/driver/stages/inspect.ax`: 786 lines (678 body + 108 header/imports)
     - `compiler/driver/stages/objemit.ax`: 4,966 lines (4,679 body + 287 header/imports)
     - `compiler/driver/stages/build.ax`: 4,640 lines (4,311 body + 329 header/imports)
   - Exact body balance: `13,107` verbatim body lines removed from `compiler/driver/pipeline.ax` == `3,439 + 678 + 4,679 + 4,311 = 13,107` verbatim body lines added under `compiler/driver/stages/`. (`1,908` body lines remain in `pipeline.ax`; `1,908 + 13,107 = 15,015 == 15,693 - 678`.)
   - Every file under `compiler/driver/` is now well below ~6k lines (largest: `compiler/driver/stages/objemit.ax` at 4,966 lines).

3. **Documentation & maps**:
   - `compiler/README.md`: added module map rows for `compiler/driver/stages/{build,frontend,inspect,objemit}.ax`.
   - `tools/archcheck_rules.txt`: added comment noting `compiler/driver/stages/` remains in the `driver` layer (T499m).
   - `tools/affected_map.txt`: added comment noting `compiler/driver/stages/` inherits the `compiler/driver` row (T499m).

## Files changed

- compiler/README.md
- compiler/driver/pipeline.ax
- compiler/driver/stages/build.ax
- compiler/driver/stages/frontend.ax
- compiler/driver/stages/inspect.ax
- compiler/driver/stages/objemit.ax
- tools/affected_map.txt
- tools/archcheck_rules.txt

## Tests

All compiler builds, equivalence checks, and `axtest.py` runs were executed in the isolated snapshot `build-snap-T499m/` (based on HEAD `5cd32b18` + only T499m changes, with all 47 selfhost bundle generators / 163 files regenerated cleanly in 29.3s with no generator edits needed):

- **Stage-3 fixed point** (`python .claude/skills/axiom-tasks/scripts/build_locked.py -- python tools/build_axiomc.py --root build-snap-T499m --out build-snap-T499m/build --stage 3 --cache-dir _workspaces/artifacts/compiler-cache`):
  - Initial reduced stage-1 bundle hit `axiomc1: stage-1 stub reached #00457`; `build_axiomc.py` automatically rebuilt stage 1 from the complete bundle.
  - `STAGE1 OK`: `build-snap-T499m/build/axiomc1.exe` (51,601,920 bytes, sha256 `82b71c281e1ad332`)
  - `SEED-A (O1) OK`, `STAGE2 (O1) OK`, `STAGE3 (O1) OK`: `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == c5c4adff789161a2e09abacc791d16a59062a23001a94a37a73caeb3c1c3c920` (9,760,256 bytes)
  - `STAGE0-GUARD OK: axiomc1 and B produced byte-identical .exe on 7 smoke program(s) (O1, incl. Xin chào thế giới)`
  - `BUILD-AXIOMC OK: build-snap-T499m/build/axiomc2.exe`
- **Full-corpus refactor equivalence** (`python tools/refactor_equiv.py --before _workspaces/artifacts/compiler-cache/axiomc2_O1_0d1b15f545219765.exe --after build-snap-T499m/build/dir_stage2_O1/axiomc2.exe --root build-snap-T499m --jobs 2`):
  - `before` binary `axiomc2_O1_0d1b15f545219765.exe` (9,760,256 bytes) matches T799r / HEAD `5cd32b18` across `compiler/driver/opts.ax`, `compiler/opt/mod.ax`, and `compiler/target/x64/isel.ax` (differing only in the already-proven-equiv T499l `interp.ax` split and this T499m `pipeline.ax` split).
  - `REFACTOR-EQUIV OK: 1817 files checked (1817 MIR, 1723 exe, 7 baseline-nondet-typeid MIR normalized, 10 both-failed-identically, 0 diffs) in 326.7s`
  - (Initial attempt against `build_axiomc.py`'s closest-seed `axiomc2_O1_fe694310d8f2aa61.exe` had 10/1817 diffs because that cached binary was built from pre-T799r + dirty `T558r` working-tree files `compiler/own/{cap,init,unsafe}.ax`, `compiler/traits/solver.ax`, `compiler/types/check/exprs.ax`, `compiler/types/types.ax`, `compiler/driver/opts.ax`, `compiler/opt/mod.ax`, `compiler/target/x64/isel.ax`.)
- **Targeted `axtest.py`** (`driver selfhost/driver --root build-snap-T499m --compiler build-snap-T499m/build/axiomc2.exe --no-cache`):
  - `TOTAL 88 PASS 86 FAIL 2 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`)
  - Both failures are the documented pre-existing HEAD failure `selfhost/obj_link_driver/qa_obj_link_driver_diff.ax` (`[native]` exit 113, `[native-O1]` exit 113; golden drift documented in `_workspaces/reports/T799d-qa.md`).
- **Smoke `axtest.py`** (`--smoke --seed 0 --root build-snap-T499m --compiler build-snap-T499m/build/axiomc2.exe --no-cache`):
  - `TOTAL 60 PASS 60 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 1`)
- **Static checks**:
  - `python tools/archcheck.py`: `archcheck: 293 files scanned, 0 violations`
  - `python tools/axtest_affected.py --check-map`: `MAP-CHECK OK`

## Spec deviations

none

## Follow-ups

- Reduced stage-1 stub list should be refreshed separately when convenient (`python tools/bootstrap.py --record-stage1-stubs --seed <axiomc2.exe>`).

STATUS: COMPLETE round=0
