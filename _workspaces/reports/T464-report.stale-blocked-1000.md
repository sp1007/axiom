# T464 — E12.3 — TypeKind.Vector/Mask, MIR VectorOp/Splat/Shuffle/Reduce lowering & verifier rules

## Summary

Inspected `T464` requirements (`spec/SPEC-42-simd.md`, `spec/SPEC-04-core-extensibility.md` `AXS-EXT-020`/`024`/`042`) against the full frontend-to-MIR pipeline. Per the scope guard, no compiler or test files have been modified yet because compiling and verifying `Vector<T, N>` and `Mask<N>` source programs (`tests/typeck/simd/*.ax` and `tests/mir/simd/*.ax` with `inspect --emit=mir` and `--verify-each`) strictly requires widening `locks:` to cover the following 8 files outside current `paths` + `locks` (none of which overlap `T505`):

1. `compiler/syntax/parse.ax`: `parse_generic_args` (`L1111-L1138`) delegates every `<...>` argument to `parse_type` (`L1375-L1400`), which rejects integer/const lane-count arguments (`Vector<f32, 4>`, `Vector<bool, 4>`, `Vector<f32, 3>`, `Mask<4>`, `simd_bitcast<f32, 4, f64, 4>(v)`) with `AX_PARSE_EXPECTED_TYPE` before `typeck` can run (`AXD-044` stage barrier); `parse_generic_params` (`L2420-L2445`) also needs `const N: usize` support for SIMD generic declarations (`AXS-SIMD-025`).
2. `compiler/resolve/resolver.ax`: `std.simd` arrives in `T466`, so `Vector` and `Mask` must resolve as compiler-known built-in type/path heads without emitting `AX_NAME_UNRESOLVED` (`L870-L876`), and `resolve_type` (`L1030-L1066`) must resolve `count_expr` on const generic lane arguments (`const K: usize = 4; Vector<f32, K>`).
3. `compiler/traits/solver.ax`: `satisfies_bound_depth` (`L2612-L2705`) and `type_satisfies_auto_trait` (`L2410-L2610`) evaluate `Clone`, `PartialEq`, `Eq` (integer `Vector<T, N>` and `Mask<N>` only; float vectors implement `PartialEq` but not `Eq` per `AXS-SIMD-003`), `Send`, and `Share` bounds on `TY_VECTOR` and `TY_MASK`, as well as generic impl unification (`pattern_ty_matches_target`).
4. `compiler/traits/mono.ax`: `type_contains_param` (`L118-L220`), `subst_ty_self` (`L340-L480`), and monomorphized symbol mangling must substitute generic parameters inside `TY_VECTOR` and `TY_MASK` for generic functions and `@intrinsic` SIMD calls (`simd_add<T, N>`, `simd_splat<T, N>`, etc.).
5. `compiler/own/init.ax`: `own_visit_rvalue` (`L466-L501`) and `own_bits_visit_rvalue` (`L854-L875`) run on every `check` and `inspect --emit=mir` invocation (`pipeline.ax:3306`, `own_mir_verify/session.ax:439`) and must visit operands of `MIR_RVALUE_VECTOR_OP`, `SPLAT`, `EXTRACT`, `INSERT`, `SHUFFLE`, and `REDUCE`.
6. `compiler/own/cap.ax`: `cap_visit_rvalue` (`L1020-L1049`, `L777`, `L1542`, `L2215`) runs on every `check` and `inspect --emit=mir` invocation and must visit operands of the new SIMD `MirRvalue` variants for capability conflict checking (`AX_CAP_CONFLICT_MUT` / `AX_CAP_CONFLICT_READ`, e.g. on `LoadMasked` / `Gather` slice views).
7. `compiler/opt/dce.ax`: `opt_count_rvalue_uses` (`L119-L143`) and `opt_rvalue_reads_deref` (`L181-L214`) run under `-O1 --verify-each` (`opt/mod.ax:105`) and must count local uses across SIMD `MirRvalue` operands so DCE does not strip live source locals and fail `verify_mir` with `AX_VERIFY_UNINIT_USE`.
8. `compiler/interp_opt/session.ax`: `session_is_valid_const_type` (`L300-L350`) runs during `STAGE_TYPECK` (`session_comptime_check_and_eval`, `pipeline.ax:3202`) and must accept `TY_VECTOR` and `TY_MASK` so `ConstValue.Vector` (`AXS-EXT-024`) is not rejected with `AX_TYPE_UNSUPPORTED_IN_BOOTSTRAP`.

## Files changed

- (none)

## Status

STATUS: BLOCKED round=0
