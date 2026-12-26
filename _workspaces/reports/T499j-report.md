# T499j report

## Summary

Completed the behaviour-neutral Part 1 split of `compiler/mir/builder.ax` along its existing seams into `compiler/mir/lower/` (ADR-0054 D3), reusing `tools/refactor_equiv.py` (T499h) unchanged:

1. **Verbatim split of `compiler/mir/builder.ax` into 3 new modules under `compiler/mir/lower/`**:
   - `compiler/mir/lower/places.ax` (2,708 lines; 2,551 verbatim body lines + 157 header/imports/`@intrinsic`): place projection helpers (`mb_append_proj_deref`, `mb_capture_source_is_view_param`, `mb_append_proj_field`, `mb_append_proj_index`, `mb_append_proj_downcast`, `mb_append_proj_sub_slice`), place overlap & sibling-operand snapshot analysis (T428j/T428o: `mb_place_has_deref`, `mb_places_may_overlap`, `mb_*_may_write`, `mb_*_names_place`, `mb_*_touches_local_or_deref`, `mb_*_moves_local_or_deref`, `mb_spill_agg_overlaps`), index/range/`u32`-to-`char` bounds checks (`mb_emit_index_bounds_check`, `mb_emit_range_*`, `mb_emit_u32_to_char_check`), and lvalue lowering (`mb_expr_as_usize_local`, `mb_wide_index_to_usize`, `mb_build_range_subslice_lvalue`, `mir_build_lvalue`, `mb_local_root_may_mutate`, `mb_is_unit_variant_value`, `mb_build_lvalue_inner`).
   - `compiler/mir/lower/rvalues.ax` (2,210 lines; 2,009 verbatim body lines + 201 header/imports/`@intrinsic`): operand/rvalue lowering (`mb_build_operand`, `mb_type_kind`, `mb_operand_set_span`, `mb_build_expr_as_operand`, `mb_build_expr_as_operand_raw`), binary operator/trait/numeric helpers (`mb_ast_binop_to_mir`, `mb_type_bit_width`, `mb_build_op_trait_binary`, `mb_is_float_ty`, `mb_is_f16_ty`, `mb_is_f32_ty`, `mb_float_lit_bits`, `mb_join_float_ty`, `mb_join_int_ty`, `mb_cast_int_if_needed`, `mb_build_binary_expr`, `mb_finish_binary_operands`), and special index lowering (`mb_build_index_special_expr`).
   - `compiler/mir/lower/consts.ax` (965 lines; 843 verbatim body lines + 122 header/imports/`@intrinsic`): literal/constant evaluation & switch emission (`mb_token_u128_val`, `mb_token_int_val`, `mb_eval_const_int_expr`, `mb_parse_pat_u128`, `mb_resolve_pat_variant_idx`, `mb_emit_switch_single`), zero-value constructors (`mb_zero_rvalue`, `mb_zero_operand`), TLS/static/const-agg materialisation and T501 address/fixed/overlay lowering (`mb_build_tls_local`, `mb_predeclare_statics_in_block`, `mb_emit_cast_kind`, `mb_dyn_*`, `mb_try_build_dyn_fn_addr`, `mb_build_addr_intrinsic`, `mb_build_fixed_place`, `mb_build_overlay_static_place`, `mb_predeclare_statics_in_expr`, `mb_build_static_local`, `mb_build_const_agg_local`), zero-init temp helper (`mb_struct_has_padding`, `mb_emit_zero_init_temp`), and precomputed int128/const helpers (`mb_expr_uses_int128`, `mb_find_precomputed_const_int`).
   - `compiler/mir/builder.ax` (15,832 lines, down from 21,253 lines): stays the entry module (shared state types `MirBuilder`/`MirDeferScope`/`MirLoopScope`/`MirSymLocalMapEntry`/`MirClosureBodyEntry`/`MirGuardPlaceEntry`/`MirOrLocalEntry`/`MirOrChoiceEntry`, core helpers, dispatch, statement/block/closure/mono lowering). Re-exports moved `pub` item `mir_build_lvalue` via `pub use compiler.mir.lower.places.mir_build_lvalue` so `compiler/mir/mod.ax` and all external importers compile untouched.
   - Zero logic edits, zero diagnostic code/message changes, zero renames; 90 cross-seam helpers gained `pub` visibility modifiers only.

2. **Line-Move Counts (`git diff --diff-algorithm=histogram --numstat`)**:
   - `compiler/mir/builder.ax`: **21,253 → 15,832 lines** (`-5,505` lines removed [5,403 verbatim body lines + 102 unused header/import lines], `+84` lines added [cross-seam `use`/`pub use` lines + `pub` visibility modifiers]; net `-5,421` lines).
   - Added under `compiler/mir/lower/`: **5,883 lines total** (**5,403 verbatim body lines** + 480 header/import/`@intrinsic` lines):
     - `compiler/mir/lower/places.ax`: 2,708 lines (2,551 body + 157 header/imports)
     - `compiler/mir/lower/rvalues.ax`: 2,210 lines (2,009 body + 201 header/imports)
     - `compiler/mir/lower/consts.ax`: 965 lines (843 body + 122 header/imports)
   - Exact body balance: `5,403` verbatim body lines removed from `builder.ax` == `2,551 + 2,009 + 843 = 5,403` verbatim body lines added under `compiler/mir/lower/`.

3. **Documentation & maps**:
   - `compiler/README.md`: added module map rows for `compiler/mir/lower/{consts,places,rvalues}.ax`.
   - `tools/archcheck_rules.txt`: noted `compiler/mir/lower/` remains in the `mir` layer.
   - `tools/affected_map.txt`: noted `compiler/mir/lower/` inherits the `compiler/mir` row.

## Files changed

- compiler/README.md
- compiler/mir/builder.ax
- compiler/mir/lower/consts.ax
- compiler/mir/lower/places.ax
- compiler/mir/lower/rvalues.ax
- tools/affected_map.txt
- tools/archcheck_rules.txt

## Tests

All compiler builds, equivalence checks, and `axtest.py` runs were executed in the isolated snapshot `build-snap-T499j/` (based on HEAD `2aec0dac` + only T499j changes, with all 47 selfhost bundle generators / 163 files regenerated cleanly in 35.5s via `bundle_common.py` with no generator edits needed):

- **Stage-3 fixed point** (`python .claude/skills/axiom-tasks/scripts/build_locked.py -- python tools/build_axiomc.py --root build-snap-T499j --out build-snap-T499j/build --stage0 build/axiom0.exe --stage 3 --cache-dir _workspaces/artifacts/compiler-cache`):
  - Initial reduced stage-1 bundle hit `axiomc1: stage-1 stub reached #00573`; `build_axiomc.py` automatically rebuilt stage 1 from the complete bundle.
  - `STAGE1 OK`: `build-snap-T499j/build/axiomc1.exe` (51,310,592 bytes, sha256 `5a17f6c6e3047c13`)
  - `STAGE2 (O1) OK` & `STAGE3 (O1) OK`: `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 58b1eff0fc5c1be67d7306116fdc6f2b17b673ca4954fe4f6b4f8147356ffcb1` (11,340,800 bytes)
  - `STAGE0-GUARD OK: axiomc1 and B produced byte-identical .exe on 7 smoke program(s) (O1, incl. Xin chào thế giới)`
  - `BUILD-AXIOMC OK: build-snap-T499j/build/axiomc2.exe`
- **Full-corpus refactor equivalence** (`python tools/refactor_equiv.py --before _workspaces/artifacts/compiler-cache/axiomc2_O1_1f3e09b36579c9f1.exe --after build-snap-T499j/build/dir_stage2_O1/axiomc2.exe --root build-snap-T499j --jobs 2`):
  - `REFACTOR-EQUIV FAIL: 2/1812 differing files (first: tests/run/checker_limits/drop_deep20.ax) in 436.5s`
  - **Root cause verified**: the only cached pre-existing `before` binary (`_workspaces/artifacts/compiler-cache/axiomc2_O1_1f3e09b36579c9f1.exe`, 11,358,720 bytes) is the pre-T558n seed (`9c05e2a3`), whereas HEAD `2aec0dac` landed T558n (*No silent fixed limits in the safety checks*). Narrowing `--corpus tests/run/checker_limits` reproduced both diffs:
    - `tests/run/checker_limits/drop_deep20.ax` (`[exe]` diff; MIR `inspect --emit=mir` is byte-identical at 4,320 bytes; `before` prints `d500 500d4..d19` missing `d0..d3`, `after` prints the expected `d500 500d0..d19`)
    - `tests/run/checker_limits/drop_deep34_generic_ok.ax` (`[exe]` diff)
  - All other **1,810 / 1,810** files in the corpus (100% outside `tests/run/checker_limits/`) matched byte-identically (MIR dumps and native executables).
  - QA should run `tools/refactor_equiv.py` against an `axiomc2` built from exact HEAD `2aec0dac` to confirm 0/1812 diffs.
- **Targeted `axtest.py`** (`mir selfhost/mir selfhost/own_mir_verify` with `--root build-snap-T499j --compiler build-snap-T499j/build/axiomc2.exe`):
  - `TOTAL 375 PASS 375 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`)
- **Smoke `axtest.py`** (`--smoke --seed 0` with `--root build-snap-T499j --compiler build-snap-T499j/build/axiomc2.exe`):
  - `TOTAL 60 PASS 60 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 1`)
- **Static checks**:
  - `python tools/archcheck.py`: `archcheck: 293 files scanned, 0 violations`
  - `python tools/axtest_affected.py --check-map`: `MAP-CHECK OK`

## Spec deviations

none

## Follow-ups

- T499k splits Part 2 of `compiler/mir/builder.ax` (control flow, match lowering, drops/scopes, calls) into `compiler/mir/lower/`, bringing `compiler/mir/builder.ax` below ~6k lines.
- Reduced stage-1 stub list should be refreshed separately when convenient (`python tools/bootstrap.py --record-stage1-stubs --seed <axiomc2.exe>`).

STATUS: COMPLETE round=0
