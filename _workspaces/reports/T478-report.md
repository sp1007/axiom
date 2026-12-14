# T478 report

## Summary
Implemented `@multiversion("avx2,fma", "sse4.1", ...)` function multiversioning clone lowering, per-clone `target_features` propagation, deterministic runtime/compile-time dispatcher generation, and MIR/LIR dump metadata per `SPEC-44 §4` (`AXS-CPU-030`..`034`, `REQ-SIMD-221`, `REQ-SIMD-222`, `REQ-SIMD-223`):

1. **HIR attribute parsing, validation & priority ordering (`compiler/hir/hir.ax`, `compiler/hir/lower.ax`, `compiler/hir/mod.ax`, `AXS-CPU-030`, `AXS-CPU-033`)**:
   - Added `@multiversion(...)` fields to `HirItem` (`is_multiversion`, `is_mv_clone`, `is_mv_helper`, `mv_clone_count`, `mv_clone_masks`, `mv_clone_raw_masks`, `mv_clone_items`, `mv_default_item`).
   - Added `x64_parse_attr_target_features_raw`, `x64_mv_priority_key` (encoding `(max_vec_bits, popcount(expanded), highest_bit)`), `x64_feature_canonical_name`, `x64_feature_slug_name`, and `x64_mv_clone_sym_name` (ascending bit-index `_`-joined slug with `.` replaced by `_`, e.g. `<fn>$mv$avx2_fma`, `<fn>$mv$sse4_1`, `<fn>$mv$default`).
   - Validated `@multiversion` in `hir_lower_multiversion_attrs`: rejects non-function items, statements/fields, body-less/extern declarations, `@intrinsic` declarations, functions combining `@target_feature` and `@multiversion`, empty `@multiversion()`, non-string arguments, duplicate normalized feature masks (including baseline-only masks), `"default"` appearing non-last/twice/alone (`AX_TARGET_INVALID_ATTRIBUTE`), and unknown/negated feature names (`AX_TARGET_UNKNOWN_FEATURE`). Sorts specialized clones in descending priority order.

2. **Typeck clone synthesis & legality integration (`compiler/types/check/items.ax`, `compiler/types/typeck.ax`, `compiler/types/check/unsafe_check.ax`, `AXS-CPU-031`, `AXS-CPU-011`)**:
   - Added `tc_synthesize_multiversion_clones` (invoked at the end of `typeck_into` when `errors == 0`), allocating private `HIR_ITEM_FN` clone items (`<fn>$mv$<slug>` and mandatory `<fn>$mv$default`) with synthetic symbols in `0x78000000..`, distinct `TY_FN` types carrying each clone's `target_features` mask, and splicing them directly after the dispatcher in `hir_file.items`.
   - When `std.arch.detect.detected_feature_mask` is not loaded in the compilation unit, synthesizes private fallback helpers (`cpuid_count`, `xgetbv`, `__ax_mv_detect_features`) so `@multiversion` functions work identically in both `--interp` (`--interp-cpu-features=...`) and native x64 even without an explicit `use std.arch.detect`.
   - Updated `unsafe_check` and `typeck_check_target_features` to skip redundant body checks on synthesized clones/helpers and to record `thir_record_tf_allowed_span` on `@multiversion` dispatchers so `verify_mir_target_features` permits the dispatcher's calls to higher-feature clones (`AXS-CPU-011` rule 4).

3. **MIR dispatcher generation, LIR/x64 per-clone lowering & dump metadata (`compiler/mir/mir.ax`, `compiler/mir/builder.ax`, `compiler/lir/lir.ax`, `compiler/lir/builder.ax`, `AXS-CPU-031`..`034`)**:
   - Added `target_features`, `mv_tag`, `mv_name_ptr`, `mv_name_len` to `MirBody` (zeroed in `mir_body_reset`) and `mv_tag`, `mv_name_ptr`, `mv_name_len` to `LirBody` (zeroed in `lir_body_reset`).
   - Built `mb_build_mv_dispatcher_body` in `compiler/mir/builder.ax`:
     - **Compile-time static dispatch elimination (`AXS-CPU-034`)**: when `session.target_features` (`--target-feature`) statically satisfies the highest-priority clone, emits a single unconditional `MIR_TERM_CALL` to `<fn>$mv$<top>` with no runtime feature check.
     - **Deterministic runtime dispatch (`AXS-CPU-033`)**: otherwise calls `std.arch.detect.detected_feature_mask()` (or synthetic `__ax_mv_detect_features()` when `std.arch.detect` is not imported) once and tests each specialized clone in descending priority order, falling through to `<fn>$mv$default`.
   - Propagated per-clone `target_features` from `MirBody` -> `LirBody.frame_req.target_features` -> `X64MIBody.target_features`, so each clone selects legal instructions for its feature set (e.g., `YMM` AVX2/FMA + `VZEROUPPER` in `$mv$avx2_fma`, SSE4.1 `XMM` in `$mv$sse4_1`, baseline SSE2 in `$mv$default`) while preserving identical Win64 ABI at the public symbol (`ASIMD-78`).
   - Added `// fn <name> [multiversion:dispatcher|clone] target_features=<list>` headers to `mir_print_ext` and `lir_print` only when `mv_tag != 0` (preserving byte-exact golden dumps for all non-multiversion functions).

4. **Tests (`tests/mir/multiversion/`, `tests/run/simd/multiversion/`)**:
   - `tests/mir/multiversion/multiversion_mir_lir.test` + `multiversion_mir_lir_oracle.py`: verifies `--emit=mir` and `--emit=lir` clone synthesis, descending priority ordering, per-clone `target_features`, static dispatch elimination under `--target-feature=+avx2,+fma`, native `--emit=mc` `VZEROUPPER` (`c5 f8 77`), and 8 negative attribute validation cases.
   - `tests/run/simd/multiversion/dot_and_fma.ax` & `no_std_detect_import.ax`: run tests (`interp`, `native`, `native-O1`) with pinned computed exit codes and stdout, both with and without `use std.arch.detect`.
   - `tests/run/simd/multiversion/multiversion_parity.test` + `multiversion_parity_oracle.py`: verifies bit-identical IEEE-754 `f32`/`f64` and `i32` outputs across `--interp-cpu-features={sse2, sse4.1, avx2,fma}`, static dispatch (`--target-feature=+avx2,+fma`), and native `-O0`/`-O1`, plus proves static dispatch bypasses the runtime guard via the `--interp-cpu-features=sse2` UB trap (exit `125`).

## Files changed
- compiler/hir/hir.ax
- compiler/hir/lower.ax
- compiler/hir/mod.ax
- compiler/types/typeck.ax
- compiler/types/check/items.ax
- compiler/types/check/unsafe_check.ax
- compiler/mir/mir.ax
- compiler/mir/builder.ax
- compiler/lir/lir.ax
- compiler/lir/builder.ax
- tests/mir/multiversion/multiversion_mir_lir.test
- tests/mir/multiversion/multiversion_mir_lir_oracle.py
- tests/run/simd/multiversion/dot_and_fma.ax
- tests/run/simd/multiversion/no_std_detect_import.ax
- tests/run/simd/multiversion/multiversion_parity.test
- tests/run/simd/multiversion/multiversion_parity_oracle.py

## Tests
All built and run inside `build-snap-T478/`:
- `python tools/build_axiomc.py --out build --stage 3`: `FIXED-POINT (O1) OK` (`sha256=4fd6f580cf218a0c5911f5769b27937a495d1585abd3baf5b7d3bf31b18b4f9f`, `STAGE0-GUARD OK`).
- `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --filter multiversion --no-cache -v`: `TOTAL 8 PASS 8 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`).
- `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --filter run/simd`: `TOTAL 151 PASS 151 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`).
- `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --filter selfhost/mir`: `TOTAL 7 PASS 7 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`).
- `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --filter selfhost/backend --no-cache -v`: `TOTAL 6 PASS 6 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`).
- `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --filter bundles_current --no-cache`: `TOTAL 34 PASS 34 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`).
- `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --smoke`: `TOTAL 55 PASS 55 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`).
- `python tools/archcheck.py`: `272 files scanned, 0 violations`.
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T478`: clean (0 refused).
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`.

## Spec deviations
none

## Follow-ups
none

STATUS: COMPLETE round=0
