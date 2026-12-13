# T472c report

## Summary
Implemented SPEC-44 `AXS-CPU-013` / SPEC-73 `AXS-INL-020`, `AXS-INL-021`, `AXS-INL-035` target-feature subset legality in the inliner (`compiler/opt/inline/mod.ax`).

Key changes:
- **`compiler/opt/inline/mod.ax`**:
  - Added `pub const INLINE_REASON_TARGET_FEATURE_SUBSET: u8 = 11u8;`.
  - Added `target_features: u64` to `CallGraphNode` and optional `hir: *const HirFile` / `str_in: *const StrInterner` to `CallGraph` (plus `callgraph_set_hir_context` and `callgraph_node_set_target_features`).
  - Computed effective target features via `inl_effective_target_features` / `inl_session_target_features` / `inl_item_target_features` / `inl_fn_item_target_features` / `inl_scan_attrs_target_features` using only `CORE_MODULES` (`compiler.kernel.interner`, `compiler.hir.hir`, `compiler.types.types`, `compiler.mir.mir`), matching the exact rule in `compiler/mir/builder.ax` and `compiler/lir/builder.ax` (`lb_scan_target_features`): validated `Thir.session_target_features` joined via `x64_effective_features` with `HirItem.target_features | thir_get_item_target_features | @target_feature` attrs, including `HIR_ITEM_IMPL` member lookup by `MirBody.fn_sym`/`sym`/`fn_name`.
  - Added the subset legality check `(callee_eff & ~caller_eff) != 0` in `inline_check_legality` before the recursion check and before `inline_evaluate_cost`, so `@inline(always)` and PGO/cost bonuses never override `INLINE_ILLEGAL(INLINE_REASON_TARGET_FEATURE_SUBSET)`. Narrower-into-wider (e.g. baseline into `fma`), identical (`fma` into `fma`), and superset (`fma` into `avx2,fma`) calls remain legal.
  - Because `inline_optimize_node` logs `cost_dec.block_reason` into `InlineDecisionRecord` and `inline_print` formats `legality=ILLEGAL reason=<u32>`, `reason=11` appears deterministically in the `--emit=inline` inspection trace (`AXS-INL-035`).
  - Fixed a latent `u64` checked-multiplication overflow in `callgraph_add_node` and `callgraph_propagate_summaries` (`summary_fingerprint` FNV-1a mix) by using `wrapping_mul_u64` — impl methods carry bit 31 set in `SymbolId.v` (`0x80000000+`), which previously panicked with `arithmetic overflow` when added to `CallGraph`.
- **Tests**:
  - `tests/opt/inline_target_features/`: standalone probe exercising `compiler.opt.inline` at `-O1` (`OPT_PROFILE_BALANCED_O1`) against real HIR/THIR/MIR bodies: verifies baseline -> `fma`, baseline -> `fma` + `@inline(always)`, baseline -> `avx2` + `@inline(always)`, `avx2` -> `fma` (disjoint), and baseline -> `impl` `@target_feature("fma")` method (with `fn_item == null`) are all rejected with `INLINE_REASON_TARGET_FEATURE_SUBSET` (`11`) and retain `MIR_TERM_CALL`; verifies `fma` -> baseline, `fma` -> `fma`, `avx2,fma` -> `fma`, and session `+fma` baseline -> `fma` are legal/inlined; verifies `inline_print` deterministically contains `legality=ILLEGAL reason=11`.
  - `tests/run/simd/inline_target_features/`: `fma_avx2_boundary.ax` (`interp`, `native`, `native-O1`) and `fma_avx2_boundary_o1.ax` (`-O1`) verify bit-exact `-2^-60` (`0xBC30000000000000`) FMA cancellation and AVX2 `f32x8` results against the oracle; `check_inline_tf_objdump.test` disassembles the `-O1` COFF object with GNU `objdump -d` and confirms no `vfmadd*` and no `%ymm` register appear in any baseline caller (`base_calls_fma`, `base_calls_fma_always`, `base_calls_avx2_always`), each retains a `call`, and the `@target_feature("fma")` callees emit `vfmadd*`.

## Round 1
Addressed both Round 0 QA findings (`_workspaces/reports/T472c-qa.md`) and both non-blocking notes:
- **F1 (`CORE_MODULES` compatibility)**: Removed the `compiler.mir.builder` import from `compiler/opt/inline/mod.ax` and reverted `compiler/mir/builder.ax` to `HEAD`. Moved the target-feature computation helpers (`inl_scan_attrs_target_features`, `inl_session_target_features`, `inl_item_target_features`, `inl_fn_item_target_features`, `inl_effective_target_features`) directly into `compiler/opt/inline/mod.ax` using only `CORE_MODULES` (`compiler.kernel.interner`, `compiler.hir.hir`, `compiler.types.types`, `compiler.mir.mir`), fixing all 5 `CORE_MODULES`-based LTO/PGO-GC tests (`opt_lto_engine.test`, `opt_pgo_gc_engine.test`, `strict_probe_lto.test`, `strict_probe_pgo_gc.test`, `e15_6_lto_pgo_gc_oracle.test`).
- **N1 (lookup parity)**: `inl_fn_item_target_features` now delegates directly to `inl_item_target_features(thir, item, str_in)` so both `fn_item != null` and `fn_item == null` lookup paths check `(*item).target_features | thir_get_item_target_features | inl_scan_attrs_target_features` identically.
- **F2 (`t430_modlist_nodup.test`)**: Constructed `opt_modules` in `tests/opt/inline_target_features/opt_inline_tf_oracle.py` with `list(got.PIPELINE_MODULES)` + `.extend(extra_modules)` (zero duplicates) so `t430_modlist_nodup.test` stays at `lists=17` and passes.
- **N2 (standard build dir)**: Rebuilt stage-3 `axiomc.exe` into `build-snap-T472c/build` (`--out build --stage 3`).

## Files changed
- compiler/opt/inline/mod.ax
- tests/opt/inline_target_features/inline_target_features.test
- tests/opt/inline_target_features/opt_inline_tf_oracle.py
- tests/opt/inline_target_features/opt_inline_tf_probe.ax.in
- tests/run/simd/inline_target_features/check_inline_tf_objdump.py
- tests/run/simd/inline_target_features/check_inline_tf_objdump.test
- tests/run/simd/inline_target_features/fma_avx2_boundary.ax
- tests/run/simd/inline_target_features/fma_avx2_boundary_o1.ax

## Tests
All Round 1 builds and test runs were executed in the isolated snapshot `build-snap-T472c`:
- `python tools/build_axiomc.py --out build --stage 3 --cache-dir ..\ _workspaces\artifacts\axiomc-cache`: `FIXED-POINT (O1) OK`, `sha256(axiomc2_O1) == sha256(axiomc3_O1) == 87ffca94fbff74b43f7aaaae361a977de3246b522154be08a652cf1bed4897e3`
- `python tools/archcheck.py`: `271 files scanned, 0 violations`
- `python tools/axtest.py --compiler build/axiomc.exe --filter conformance/p15/t430_modlist_nodup/t430_modlist_nodup.test --no-cache`: `TOTAL 1 PASS 1 FAIL 0 SKIP 0 XFAIL 0`
- `python tools/axtest.py --compiler build/axiomc.exe --filter inline_target_features --verbose --no-cache`: `TOTAL 7 PASS 7 FAIL 0 SKIP 0 XFAIL 0`
- `python tools/axtest.py --compiler build/axiomc.exe --filter run/opt_lto/opt_lto_engine.test --no-cache`: `TOTAL 1 PASS 1 FAIL 0 SKIP 0 XFAIL 0`
- `python tools/axtest.py --compiler build/axiomc.exe --filter run/opt_pgo_gc/opt_pgo_gc_engine.test --no-cache`: `TOTAL 1 PASS 1 FAIL 0 SKIP 0 XFAIL 0`
- `python tools/axtest.py --compiler build/axiomc.exe --filter opt/optir_verify_bounds/strict_probe_lto.test --no-cache`: `TOTAL 1 PASS 1 FAIL 0 SKIP 0 XFAIL 0`
- `python tools/axtest.py --compiler build/axiomc.exe --filter opt/optir_verify_bounds/strict_probe_pgo_gc.test --no-cache`: `TOTAL 1 PASS 1 FAIL 0 SKIP 0 XFAIL 0`
- `python tools/axtest.py --compiler build/axiomc.exe --filter conformance/p15/e15_6_lto_pgo_gc/e15_6_lto_pgo_gc_oracle.test --no-cache`: `TOTAL 1 PASS 1 FAIL 0 SKIP 0 XFAIL 0`
- `python tools/axtest.py --compiler build/axiomc.exe --smoke`: `TOTAL 58 PASS 58 FAIL 0 SKIP 0 XFAIL 0`
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T472c`: exit 0
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`

## Spec deviations
none

## Follow-ups
- **Other interprocedural passes (out of scope for T472c)**:
  - `compiler/opt/ipa/mod.ax`: `SpecializationKey.target_feature_mask` is currently initialized to `0u64` and never populated from `CallGraphNode.target_features`; identical-function merging in `ipa` and `compiler/opt/lto/mod.ax` does not yet check `target_features` equality before merging two bodies (merging a baseline body with a `@target_feature("avx2")` / `"fma"` body would violate `AXS-CPU-013`). Both `devirt` and `lto` already route inlining through `inline_optimize_node`/`inline_optimize_callgraph`, so they automatically inherit T472c's legality gate.
  - `compiler/parser/session.ax`: `session_parse_virtual_file` calls `ax_lex_result_free(mut_view(lex_res))` before returning `ParseResult`, which frees the lexer arena holding string literal bytes (`AstLiteral.str_ptr`) before HIR lowering reads `@target_feature("...")` strings. Our probe avoids this by using `session_lex_virtual_file` + `session_parse_tokens` and freeing `lex_res` after lowering.

STATUS: COMPLETE round=1
