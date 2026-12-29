# T651v report — --low-memory per-module build resolves std imports

## Root cause
`driver_build_low_memory_per_module` (compiler/driver/stages/build.ax) ran the discovery
context's source-stage mem-limit check (`pipe_check_mem_limit(disc_ptr, STAGE_SOURCE)`)
immediately after `pipeline_stage_source`, before copying module/std texts into `lm_arena`.
`pipe_check_mem_limit` releases the project arena (T799b), and `pipe_release_project_arena`
keeps only user file texts in low-memory mode (`keep_text = dep || (low_memory && !is_std)`)
— std file texts are dropped. The discovery copy therefore handed every per-unit context
empty std files, so `use std.io.println` failed with `AX_NAME_UNRESOLVED_IMPORT` in the
child unit compile. This is the sole remaining Windows CI hosted-subset failure
(9322 total, 9317 pass, 1 fail).

## Reproduction (before fix, HEAD 66023f11 compiler built in snapshot)
- Linux target: `--low-memory` build of the three_mod fixture passed (host std set differs).
- `--target x86_64-windows`: reproduced the CI error exactly —
  `error[AX_NAME_UNRESOLVED_IMPORT] --> src/fmt.ax:3:5 use std.io.println` (plus stdio/write), exit 1.

## Fix
Defer the discovery source-stage mem-limit check until after module/std texts and project
settings are copied into `lm_arena`, just before `pipeline_ctx_dealloc(disc_ptr)`. On limit
failure: flush diagnostics, dealloc discovery ctx, destroy `lm_arena`, return `AX_EXIT_DIAG`.
No memory-behavior change elsewhere: the check still runs before any unit compiles and
`heap_peak` is monotonic, so an exceeded limit is still caught. Early fallback returns
(non-EXE/freestanding/kernel, `mod_count <= 1`) skip the discovery check as before in
effect — the normal pipeline performs its own stage-boundary check.

## Verification (snapshot build-snap-T651v)
- `python3 tools/build_axiomc.py --stage 3`: FIXED-POINT (O1) OK,
  sha256 e57dca88cba81a50… (7,995,904 bytes).
- three_mod `--low-memory --target x86_64-windows` -O0 and -O1: exit 0, PE32+ produced
  (was exit 1 with the CI error). Linux target -O0/-O1: exit 0; run prints
  `Xin chào thế giới / 142`, exit 42.
- Targeted: `axtest --filter low_memory --no-cache -j 2`: TOTAL 6 PASS 4 FAIL 0 SKIP 2
  (incl. `build/low_memory/low_memory_per_module.test` PASS; 2 skips are pre-existing
  windows-only TODO(T066e) entries).
- Smoke: TOTAL 59 PASS 54 FAIL 0 SKIP 5. Archcheck: 511 files, 0 violations.
- Windows CI hosted subset remains the final proof after push (acceptance line 2).

## Files changed
- compiler/driver/stages/build.ax
- _workspaces/reports/T651v-report.md

STATUS: COMPLETE round=0
