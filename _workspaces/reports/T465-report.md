# T465 — E12.3 — Oracle MIR interpreter & const evaluator for Vector<T, N> and Mask<N>

## Summary

The oracle (`--interp` and const evaluation) evaluates every SIMD MIR rvalue of T464 lane by lane, and `-O1` constant folding
folds the integer / mask subset of them. Native codegen is out of scope (E12.4), so every run test carries `// native-after: T472`.

### Oracle (compiler/interp/interp.ax)
- `exec_assign_simd` (dispatched from `exec_single_mir_stmt` for the six rvalue kinds) with a lane kernel `simd_*`; a lane is a u64 bit
  pattern (integers zero-extended from their width, floats as IEEE bits, mask lanes 0 / 1). Results are computed into scratch lane
  buffers and stored only when no trap occurred.
- `Splat`, `Extract`, `Insert` (dynamic lane index >= N panics "index out of bounds"), `Shuffle`, all `VectorOp`s: checked `+ - * / % << >>`,
  `Neg`/`Abs`, `wrapping_*`, `saturating_*`, bit ops, `Min`/`Max`, comparisons -> `Mask<N>`, `Select`, `Cast` (int<->int, int<->float with
  round-to-nearest-even, float->int saturating NaN -> 0, f32<->f64), `Bitcast` (byte image re-packing), IEEE float arithmetic / `sqrt` /
  `floor` / `ceil` / `round` / `trunc` / `fma` through the soft-float `sf_*` routines (never the host FPU).
- Checked lane traps are reported for the lowest failing lane (`panic: division by zero` before a later `T.MIN / -1` overflow and the
  reverse), with the scalar messages (exit 101).
- Reductions: integer add / mul wrap, `AddChecked` left to right (traps), min / max, and / or / xor; float `AddOrdered` / `MulOrdered`
  strictly left to right (optional `init`), `Add` / `Mul` by the canonical halving tree (`S[j] = L[j] + H[j]`), min / max with
  minimumNumber semantics; mask `All` / `Any` / `None` / `Bitmask`.
- Memory: `LoadMasked`, `Gather`, `StoreMasked`, `Scatter` read the `view<[T]>` / `mut_view<[T]>` fat pointer; an inactive lane performs no
  access and never faults, active lanes are bounds-checked (including `offset + i` overflow) before any store (no partial writes), stores
  commit in ascending lane order (highest lane wins a duplicate scatter index); active accesses go through the oracle race / atomic recorders.
- Const evaluation: `const V: Vector<T, N> = ...` / `Mask<N>` is accepted by `session_is_valid_const_type` and its value is returned as the
  memory image (CONST_AGGREGATE) which the builder / interpreter already consume; trapping lanes surface as `AX_CONST_OVERFLOW`,
  `AX_CONST_DIV_ZERO`, `AX_CONST_SHIFT_RANGE` (ui test `const_items_neg.ax`).

### Constant folding (compiler/opt/const_fold.ax)
- Only for bodies that contain a SIMD rvalue: single-definition vector / mask locals with known operands remember their lanes (`vec_ptrs`,
  copies `_x = copy _y` propagate them). `Extract`, `Reduce` (integer and mask reductions) fold to `_x = const <v>`; a uniform vector / mask
  result is rewritten to `Splat(N; const <lane>)`; `Insert`, `Shuffle`, `Select`, comparisons, `Cast`, `Bitcast`, and every integer / mask
  `VectorOp` are evaluated. A lane that would trap, a float lane, and the four memory operations are never folded.

## Decisions
1. **No new module file**: the selfhost bundle module lists (tests/selfhost/**, outside this task's paths) are explicit, `opt` precedes `interp` and
   must not import it, and `interp` bundles do not contain `opt.const_fold`. The integer / mask lane kernel therefore exists twice
   (`simd_int_binop` ... in interp.ax, `opt_simd_int_binop` ... in const_fold.ax) written from the same rules. Their agreement is enforced
   by the tests: `tests/opt/simd_const/fold_int_*.ax` / `fold_masks.ax` run at `-O1` (folded) and compare against references computed by
   Python, exactly like `tests/mir/simd_interp/int_lanes_*.ax` do at `-O0` (oracle).
2. **Float lanes are never folded** (SPEC-41 AXS-FLT-014 policy of `const_fold.ax`: strict IEEE is computed by the oracle and native code only).
3. **CONST_VECTOR is not produced** (T464 documented it as T465's job): a vector / mask `const` is stored as its layout image (CONST_AGGREGATE),
   because the builder (`mb_build_const_agg_local`), `get_local_ptr` and the interpreter's const allocation already consume that form and the
   files that would need a CONST_VECTOR reader (builder.ax, frame.ax) are outside this task's paths. The u64-lane representation stays
   documented in types.ax for a later task.
4. **Trap vs `AX_CONST_*`**: the oracle's panic message mapping (`interp_panic_sv`) turns the three trap kinds into the const diagnostics.
5. Limitation: a `Vector` / `Mask` larger than 256 bytes cannot be passed by value across a call (`InterpValue` is 32 x u64); every vector of
   the tests fits. Not changed (value.ax / frame.ax design).
6. `// native-after: T472` on every run test of `tests/mir/simd_interp` and `tests/opt/simd_const`; T472 / T473 must remove it (their `paths:` do
   not list these directories - the architect should add them).

## Tests (all references independent of the compiler: Python integers, numpy float32 / float64, exact rationals for fma)
- `tests/mir/simd_interp/gen_simd_interp.py` regenerates the generated files (static fixtures; not a selfhost bundle generator).
- `int_lanes_<T>.ax` (10 integer types x 20 binary ops, unary ops, comparisons + select, reductions, lane extract / insert / shuffle),
  `float_lanes_f32/f64.ax` (add sub mul div rem min max neg abs sqrt floor ceil trunc round fma, comparisons, ordered / tree reductions with
  cancellation cases), `int_cast.ax`, `float_cast.ax`, `bitcast.ax` (17 shapes), `mask_lanes.ax` (N = 2..64), `lane_counts.ax`, `mem_masked.ax`
  (masked load / store with inactive out-of-bounds lanes, gather, scatter with duplicate indices), `aggregates.ax`, `const_items.ax`,
  `const_items_neg.ax` (ui), 17 `trap_*.ax` arithmetic traps incl. lane-precedence pair, 8 `trap_mem_*` / `trap_lane_*` bounds traps.
- `tests/opt/simd_const/`: `fold_int_<T>.ax` (8 types) and `fold_masks.ax` run at `-O1`; `fold_trap_*.ax` (a trapping lane is not folded, same
  message); `fold_dump.test` (mir-opt dump: `_0 = const 28 / 9 / 33 / 13 / 64 / 1`, `Splat(4; const 7)`, overflowing add left unfolded) and
  `fold_verify_each.test` (`--verify-each`).

## Results (snapshot build-snap-T465, axiomc2 built from the change set, `-j 2 --no-cache`)
- Build: STAGE1/2/3 OK, fixed point, STAGE0-GUARD OK.
- `taskgate.py --task T465`: own 61 ids PASS 61 (103 native legs SKIP via native-after), affected 713 ids, smoke 35 ids; TOTAL 1583 PASS 1479
  FAIL 1 SKIP 103; the single failure is `conformance/p11/e11_2_atomics/litmus_atomic_ptr_tagged_epoch.ax [interp]`
  (AX_UNSAFE_INTERP_UB), the pre-existing failure of running task T311 (identical to T464's gate, not touched here). archcheck: 252 files, 0
  violations; smoke-check OK; `unmatched changed files: none`; WEAK-NATIVE: none of the task's tests.
- `bundles_current` (all 34 selfhost groups, bundles regenerated by the snapshot): TOTAL 34 PASS 34.

## Files changed

- compiler/interp/interp.ax
- compiler/interp_opt/session.ax
- compiler/opt/const_fold.ax
- tests/mir/simd_interp/aggregates.ax
- tests/mir/simd_interp/bitcast.ax
- tests/mir/simd_interp/const_items.ax
- tests/mir/simd_interp/const_items_neg.ax
- tests/mir/simd_interp/float_cast.ax
- tests/mir/simd_interp/float_lanes_f32.ax
- tests/mir/simd_interp/float_lanes_f64.ax
- tests/mir/simd_interp/gen_simd_interp.py
- tests/mir/simd_interp/int_cast.ax
- tests/mir/simd_interp/int_lanes_i16.ax
- tests/mir/simd_interp/int_lanes_i32.ax
- tests/mir/simd_interp/int_lanes_i64.ax
- tests/mir/simd_interp/int_lanes_i8.ax
- tests/mir/simd_interp/int_lanes_isize.ax
- tests/mir/simd_interp/int_lanes_u16.ax
- tests/mir/simd_interp/int_lanes_u32.ax
- tests/mir/simd_interp/int_lanes_u64.ax
- tests/mir/simd_interp/int_lanes_u8.ax
- tests/mir/simd_interp/int_lanes_usize.ax
- tests/mir/simd_interp/lane_counts.ax
- tests/mir/simd_interp/mask_lanes.ax
- tests/mir/simd_interp/mem_masked.ax
- tests/mir/simd_interp/trap_abs_min.ax
- tests/mir/simd_interp/trap_add_overflow_i32.ax
- tests/mir/simd_interp/trap_add_overflow_u8.ax
- tests/mir/simd_interp/trap_div_min_neg1.ax
- tests/mir/simd_interp/trap_div_zero.ax
- tests/mir/simd_interp/trap_lane_extract_dynamic_oob.ax
- tests/mir/simd_interp/trap_lane_insert_dynamic_oob.ax
- tests/mir/simd_interp/trap_mem_gather_active_oob.ax
- tests/mir/simd_interp/trap_mem_load_active_oob.ax
- tests/mir/simd_interp/trap_mem_load_offset_overflow.ax
- tests/mir/simd_interp/trap_mem_load_offset_past_end.ax
- tests/mir/simd_interp/trap_mem_scatter_active_oob.ax
- tests/mir/simd_interp/trap_mem_store_active_oob.ax
- tests/mir/simd_interp/trap_mul_overflow_i64.ax
- tests/mir/simd_interp/trap_mul_overflow_u64.ax
- tests/mir/simd_interp/trap_neg_min.ax
- tests/mir/simd_interp/trap_precedence_div_zero_before_overflow.ax
- tests/mir/simd_interp/trap_precedence_overflow_before_div_zero.ax
- tests/mir/simd_interp/trap_reduce_add_checked.ax
- tests/mir/simd_interp/trap_rem_min_neg1.ax
- tests/mir/simd_interp/trap_rem_zero_u32.ax
- tests/mir/simd_interp/trap_shl_count_eq_bits.ax
- tests/mir/simd_interp/trap_shr_count_negative.ax
- tests/mir/simd_interp/trap_sub_overflow_i8.ax
- tests/mir/simd_interp/trap_sub_underflow_u16.ax
- tests/opt/simd_const/fold_dump.ax
- tests/opt/simd_const/fold_dump.test
- tests/opt/simd_const/fold_int_i16.ax
- tests/opt/simd_const/fold_int_i32.ax
- tests/opt/simd_const/fold_int_i64.ax
- tests/opt/simd_const/fold_int_i8.ax
- tests/opt/simd_const/fold_int_u16.ax
- tests/opt/simd_const/fold_int_u32.ax
- tests/opt/simd_const/fold_int_u64.ax
- tests/opt/simd_const/fold_int_u8.ax
- tests/opt/simd_const/fold_masks.ax
- tests/opt/simd_const/fold_trap_add_overflow.ax
- tests/opt/simd_const/fold_trap_div_zero.ax
- tests/opt/simd_const/fold_trap_min_neg1.ax
- tests/opt/simd_const/fold_trap_shift_range.ax
- tests/opt/simd_const/fold_verify_each.test

STATUS: COMPLETE round=0
