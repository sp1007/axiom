# T464 — E12.3 — TypeKind.Vector/Mask, MIR VectorOp/Splat/Extract/Insert/Shuffle/Reduce lowering & verifier rules

## Summary

`Vector<T, N>` and `Mask<N>` are first-class compiler-known types in self-hosted `axiomc` (SPEC-42 AXS-SIMD-001..004,
SPEC-04 AXS-EXT-020), `simd_*` intrinsic calls and the lane-wise operators lower to the six SIMD MIR rvalues
(AXS-SIMD-033 item 1, SPEC-04 AXS-EXT-042), and the MIR verifier checks every rule of AXS-SIMD-033 item 2.

### Types (compiler/types)
- `TY_VECTOR` (57) / `TY_MASK` (58): `elem` + lane count in `array_len` (Mask records `elem = bool`), hash-consed like
  `[N]T` (`intern_vector_ty`, `intern_mask_ty`); `TY_BUILTIN_SIMD` (59) reserved; `CONST_VECTOR` (7) defines the
  `ConstValue.Vector` representation (AXS-EXT-024: `int_val` = lanes, `agg_data` = N packed u64 lane bit patterns) —
  its evaluator is T465.
- Validation in `hir_type_to_typeid`: element must be one of the twelve `SimdElement` kinds (or a generic parameter)
  else `AX_SIMD_INVALID_ELEMENT`; lanes must be 2/4/8/16/32/64 else `AX_SIMD_INVALID_LANES`.
- `type_is_copy`, unification, substitution (types.ax, mono.ax), `Send`/`Share` structural rules and built-in
  `Copy`/`Clone`/`PartialEq`/`Default` (all) and `Eq`/`Hash` (integer vectors and masks only) in solver.ax.
- Layout (layout.ax, AXS-SIMD-004): `size = N * size_of(T)`, `align = min(size, 32)`; Mask `size = N`,
  `align = min(N, 16)`.

### Typing (typeck.ax)
- `simd_*` intrinsics (names/shapes/op codes in types.ax: 20 binary, 8 unary + fma, 6 comparisons, select, splat,
  extract, insert, shuffle, 14 reductions, cast, bitcast, load_masked, gather, store_masked, scatter) are typed per
  call by `tc_check_simd_call`, with the expected type supplying the result of `simd_splat`/`simd_cast`/`simd_bitcast`.
  Constant lane index `>= N` → `AX_SIMD_LANE_OUT_OF_RANGE`; non-literal selector array or selector `>= 2N` →
  `AX_SIMD_SHUFFLE_OUT_OF_RANGE`; unequal byte sizes or a Mask operand in bitcast → `AX_SIMD_BITCAST_SIZE_MISMATCH`;
  cast across lane counts, mixed element types, scalar broadcast, `[N]T` coercion, `if mask` → `AX_TYPE_MISMATCH`;
  float bitwise/shift, ordering operators on vectors, arithmetic on masks → `AX_TYPE_OPERATOR`.
- Operators: `+ - * / % & | ^ << >>`, unary `-`, `!`/`~` on homogeneous vectors/masks; `==`/`!=` give `bool`
  (whole-value PartialEq, AXS-SIMD-003/030).

### MIR (mir.ax, builder.ax) and verifier (verifier.ax)
- Kinds `MIR_RVALUE_VECTOR_OP` (10) .. `MIR_RVALUE_REDUCE` (15); all operands in `operands[]`, op code in `bin_op`,
  lanes in `repeat_count` (Shuffle: `N | M << 32`, selectors as `u32` constant operands). Text form (printer + both
  MIR text parsers): `VectorOp(Add, 4; a, b)`, `Splat(4; x)`, `Extract(4; v, i)`, `Insert(4; v, i, x)`,
  `Shuffle(4, 4; a, b, [0, 5, 2, 7])`, `Reduce(AddOrdered, 4; v)`; `type N = Vector<f32, 4>;` / `type N = Mask<4>;`
  declarations in `.mir` text.
- Vector `==`/`!=` lower to `VectorOp(Eq|Ne)` + `Reduce(MaskAll|MaskAny)`, mask `==`/`!=` to `VectorOp(BitXor)` +
  `Reduce(MaskNone|MaskAny)`. `simd_store_masked`/`simd_scatter` are unit-typed `VectorOp(StoreMasked|Scatter)`
  statements (never pure, so DCE keeps them).
- Verifier: every Vector/Mask local well formed; per-op operand/destination rules (identical types for lane-wise ops,
  comparisons → `Mask<N>`, Select `(Mask<N>, V, V) -> V`, Splat/Extract/Insert element rules and constant index
  `< N`, Shuffle selectors `< 2N` and count `== M`, Bitcast byte-size equality, Reduce destination `T` / `bool` /
  `u64`, masked/indexed memory operand shapes) → `AX_VERIFY_TYPE_MISMATCH`.
- Operand visitors extended to the SIMD kinds: own/init.ax (2), own/cap.ax (4 use visitors + the 2 sites that end
  the capability of a moved operand, so two masked stores through re-borrowed `mut_view(*dst)` do not conflict; the
  capability-flow propagation sites are deliberately not extended — vector values carry no capability), opt/dce.ax (use counts,
  deref reads), mir/drop.ax (5), mir/async_lower.ax (3).

### Front end
- parse.ax: after a `Vector` / `Mask` head an integer-literal generic argument is accepted and recorded as an array
  type node without element (`count_expr` = literal) — no AST change needed.
- resolver.ax: unresolved single-segment `Vector<...>` / `Mask<...>` heads stay unbound without
  `AX_NAME_UNRESOLVED` (their arguments are still resolved).

## Decisions (for the architect)
1. **Bootstrap form, no const generics** (BOOTSTRAP-SHORTCUT(T466) in types.ax, typeck.ax, parse.ax, resolver.ax):
   `Vector`/`Mask` are compiler-known heads (a user item of the same name wins), the lane count is an integer
   literal, and `simd_*` intrinsics are declared with any generic parameters (`@intrinsic fn simd_add<V>(a: V, b: V)
   -> V { a }`); their declared signature is not used — only the arity is checked. T466 can declare them in
   `std.simd` the same way until const generics exist.
2. **Diagnostic numbers**: `AX_SIMD_INVALID_ELEMENT` .. `AX_SIMD_BITCAST_SIZE_MISMATCH` = 300..304 (a free block above
   256, to avoid colliding with codes parallel tasks add next to 257).
3. Shuffle selectors must be an array literal of integer literals (spec: compile-time constant array); a const item
   is not yet accepted. Constant lane indices are integer literals; dynamic indices are checked at run time (T465).
4. `simd_store_masked` / `simd_scatter` are `VectorOp` statements with a unit destination rather than calls
   (spec item "statements / calls"), so all SIMD effects stay visible to the verifier and to T465.
5. The MIR text form of Shuffle is `Shuffle(N, M; ...)` (not `N -> M`): `->` marks a call terminator in the
   verifier's MIR text grammar.

## Tests
- tests/typeck/simd/simd_types_neg.ax (ui): invalid element (bool, i128, char) and lane counts (3, 0, 128, Mask 1, 6).
- tests/typeck/simd/simd_ops_neg.ax (ui): lane/shuffle/bitcast/cast/mixed-type/broadcast/operator/annotation/`if m`.
- tests/typeck/simd/simd_ops_pos.{ax,test}: every intrinsic shape and operator, boundaries accepted.
- tests/mir/simd/emit_mir.test, verify_each.test, verify_each_o1.test on lowering.ax: all six rvalues in the dump,
  `check --verify-each` and `-O1 --verify-each`.
- tests/mir/simd/verify_*.{mir,test}: one well-formed body plus 12 verifier rejections.

## Files changed

- compiler/diag/code.ax
- compiler/mir/async_lower.ax
- compiler/mir/builder.ax
- compiler/mir/drop.ax
- compiler/mir/mir.ax
- compiler/opt/dce.ax
- compiler/own/cap.ax
- compiler/own/init.ax
- compiler/resolve/resolver.ax
- compiler/syntax/parse.ax
- compiler/traits/mono.ax
- compiler/traits/solver.ax
- compiler/types/layout.ax
- compiler/types/typeck.ax
- compiler/types/types.ax
- compiler/verify/verifier.ax
- tests/mir/simd/emit_mir.test
- tests/mir/simd/lowering.ax
- tests/mir/simd/verify_bad_bitcast_size.mir
- tests/mir/simd/verify_bad_bitcast_size.test
- tests/mir/simd/verify_bad_cmp_dest.mir
- tests/mir/simd/verify_bad_cmp_dest.test
- tests/mir/simd/verify_bad_extract_index.mir
- tests/mir/simd/verify_bad_extract_index.test
- tests/mir/simd/verify_bad_float_bitand.mir
- tests/mir/simd/verify_bad_float_bitand.test
- tests/mir/simd/verify_bad_insert_value.mir
- tests/mir/simd/verify_bad_insert_value.test
- tests/mir/simd/verify_bad_lane_mismatch.mir
- tests/mir/simd/verify_bad_lane_mismatch.test
- tests/mir/simd/verify_bad_operand_types.mir
- tests/mir/simd/verify_bad_operand_types.test
- tests/mir/simd/verify_bad_reduce_dest.mir
- tests/mir/simd/verify_bad_reduce_dest.test
- tests/mir/simd/verify_bad_shuffle_count.mir
- tests/mir/simd/verify_bad_shuffle_count.test
- tests/mir/simd/verify_bad_shuffle_index.mir
- tests/mir/simd/verify_bad_shuffle_index.test
- tests/mir/simd/verify_bad_splat_elem.mir
- tests/mir/simd/verify_bad_splat_elem.test
- tests/mir/simd/verify_bad_vector_local.mir
- tests/mir/simd/verify_bad_vector_local.test
- tests/mir/simd/verify_each.test
- tests/mir/simd/verify_each_o1.test
- tests/mir/simd/verify_ok.mir
- tests/mir/simd/verify_ok.test
- tests/typeck/simd/simd_ops_neg.ax
- tests/typeck/simd/simd_ops_pos.ax
- tests/typeck/simd/simd_ops_pos.test
- tests/typeck/simd/simd_types_neg.ax

## Results

Built in `build-snap-T464` (`build-snap-T464/tools/build_axiomc.py --out build-snap-T464/build`): STAGE1/2/3 OK,
stage2 == stage3 (sha256 f8592ff3…), STAGE0-GUARD OK. Runner: `axtest.py --compiler build/axiomc2.exe
--exclude-requires axiom0-internal -j 4`.
- Task tests `typeck/simd mir/simd`: TOTAL 19 PASS 19.
- Affected groups `typeck/ mir/ verify/ parse/ resolve/ hir/ opt/ ui/ inspect/`: TOTAL 900 PASS 897 SKIP 3 FAIL 0.
- `--smoke`: TOTAL 56 PASS 56.
- `bundles_current` (all 34 selfhost groups, bundles regenerated by the snapshot): TOTAL 34 PASS 34.
- `conformance/ diff/`: TOTAL 1439 PASS 1437 SKIP 1 FAIL 1 — `conformance/p11/e11_2_atomics/
  litmus_atomic_ptr_tagged_epoch.ax [interp]` (AX_UNSAFE_INTERP_UB). Pre-existing at HEAD: the T542 UB-06 detector
  (HEAD~1) exposes a violation in that test program; the fix is the uncommitted change of running task T311 (its
  report: "Fixed litmus_atomic_ptr_tagged_epoch.ax … exposed by the T542 oracle detector"). The program uses no SIMD
  and T464 does not touch the interpreter.
- `archcheck.py`: 252 files scanned, 0 violations.
- Full suite (selfhost bundles beyond `bundles_current`, run/, std/) not run here: per-task gate scope per CLAUDE.md
  (task tests + affected groups + smoke + archcheck); full run is periodic.

STATUS: COMPLETE round=0
