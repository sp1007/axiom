# T428o Implementation Report — Evaluation-Time Snapshotting of Place Operands (`AXS-SEM-040`)

## Summary
Implemented SPEC-03 `AXS-SEM-040` evaluation-time snapshotting of place operands (and `AXS-SEM-044` / `AXS-SEM-043` compound and indexed assignment order) in `compiler/mir/builder.ax`, so an earlier place operand in an operand list is materialized into a fresh temporary when a later sibling operand may write memory it observes, while side-effect-free expressions (`f(a, b)`, `a + b`, `[x, y]`, etc.) keep direct place operands with zero extra temporaries.

## Rule Implemented
1. **Place-overlap extension (`mb_place_may_observe_write_to`)**:
   - Extends T428j's `mb_places_may_overlap` to also check `MIR_PROJ_INDEX` (`index_local`) and `MIR_PROJ_SUB_SLICE` (`from_local`, `to_local`) inside `src`, and routes `mb_operand_may_read_dest` through it so T428j's destination-overlap spilling remains intact and also covers indexed places.
2. **Snapshot candidate test (`mb_operand_can_observe_write`)**:
   - Returns `false` for `MIR_OP_CONST` and for non-deref, non-user-indexed `MIR_LOCAL_TEMP` / `MIR_LOCAL_CONST` places (already materialized into an unaliased temporary, e.g., `f(g(a), h(b))` gets no redundant spill).
   - Returns `true` for all other `MIR_OP_COPY` and `MIR_OP_MOVE` place operands (user locals, parameters, statics, projections, derefs, and places with non-temp index/sub-slice bounds).
3. **Conservative "may write" predicate (`mb_expr_may_write` / `mb_block_may_write`)**:
   - Returns `true` if a later sibling HIR expression contains:
     - Any assignment (`HIR_STMT_ASSIGN`, including compound assignments and raw-pointer stores `*p = ...`),
     - Any regular/method/trait/atomic/FFI call (`HIR_EXPR_CALL`, `HIR_EXPR_METHOD_CALL`, or `HIR_EXPR_BINARY` / `HIR_EXPR_UNARY` / `HIR_EXPR_INDEX` with a resolved operator-trait method; excluding pure compile-time builtins `size_of`, `align_of`, `null`, `null_mut`, `needs_drop`, `fn_addr`, `static_addr`, and recursing into operands of `len`, `is_null`, enum tuple variant constructors, and pure `INTR_MIR_OP` intrinsics),
     - Any `mut_view(..)` (`HIR_EXPR_VIEW` with `is_mut == true`) or `address_of(..)` / `address_of_mut(..)` / `addr_of(..)`,
     - Any `.await` (`HIR_EXPR_AWAIT`),
     - Any closure construction with `CAP_MUT_VIEW` or `CAP_MOVE` captures (`HIR_EXPR_CLOSURE`),
     - Any `for` loop (`HIR_EXPR_FOR`), `?` (`HIR_EXPR_TRY`), jump (`HIR_EXPR_JUMP`), or block binding / semicolon statement whose type needs drop (`mir_type_needs_drop_in`, since scope exit runs `Drop.drop`).
   - Returns `false` for pure literals, paths, field/tuple/index projections, casts, shared `view(..)`, pure operators, and pure aggregates — giving **zero** extra temporaries on `f(a, b)`, `a + b`, `[x, y]`, etc.
4. **`O(N)` list scanning (`mb_last_write_in_expr_list` / `mb_last_write_in_field_list`)**:
   - Computes the highest sibling index `last_w >= 1` whose expression has `mb_expr_may_write == true` in one linear pass; during left-to-right lowering, operand `i` is spilled via `mb_spill_operand_ty` iff `any_w && i < last_w && mb_operand_can_observe_write`.
   - `mb_spill_operand_ty` resolves the operand's exact THIR type (`mb_expr_ty`, falling back to `mir_drop_place_type`), preserves `op.location` on the emitted statement (keeping T498f diagnostic spans exact), and preserves `MIR_OP_MOVE` ownership transfer + `b.current_drops` tracking so a moved-from place transitions to `MOVED` before later siblings run.

## Call Sites Updated in `compiler/mir/builder.ax`
1. **Call expressions (`HIR_EXPR_CALL`)**: snapshots `callee_op` and arguments `args[0..n-1]` before later writing arguments; guards `MIR_TERM_CALL` emission with `if b.is_diverged { return; }`.
2. **Method calls (`HIR_EXPR_METHOD_CALL`)**: snapshots by-value receiver `op0` and explicit arguments before later writing arguments; guards `MIR_TERM_CALL` emission with `if b.is_diverged { return; }`.
3. **MIR-op intrinsics (`mb_build_intrinsic_mir_op`)**: snapshots `arg0` before `arg1` for 2-arg intrinsics (`wrapping_*`, `saturating_*`, `rotate_*`, `copysign`).
4. **Atomic method calls (`mb_try_build_atomic_method_call`)**: snapshots receiver `ptr_op` before `arg0`/`arg1` and `exp_op` before `des_op` in `cmpxchg`/`cmpxchg_weak`.
5. **Binary & comparison expressions (`mb_build_binary_expr` -> `mb_finish_binary_operands`) & operator-trait binary (`mb_build_op_trait_binary`)**: snapshots `lhs` before `rhs` when `right_expr` may write; guards `TY_PTR` / trait `MIR_TERM_CALL` with `if b.is_diverged { return; }`.
6. **Array aggregates & repeats (`HIR_EXPR_ARRAY`)**: snapshots `elem_op` before `count_expr` for repeats and list elements before later writing elements.
7. **Tuple aggregates (`HIR_EXPR_TUPLE`)**: snapshots elements before later writing elements.
8. **Struct & enum-struct literals (`HIR_EXPR_STRUCT`)**: scans `(*expr).fields` in **source order** (`pos_idx`) and snapshots earlier-written field operands before later-written writing fields, regardless of declaration order (`target_idx`).
9. **Enum tuple variant constructors (`thir_get_expr_variant < 256`)**: snapshots variant arguments before later writing arguments.
10. **Index & range-subslice expressions (`mir_build_lvalue` `HIR_EXPR_INDEX`, `mb_build_range_subslice_lvalue`, `mb_build_index_special_expr`)**:
    - Snapshots `start_loc` before `end_expr` in `base[start..end]`.
    - Snapshots non-temp `index_local` / `from_local` / `to_local` inside `base_pl` before writing `idx_arg` (`mat[j][{ j = 1; 0 }]`), and snapshots mutable `Copy` slice-view / pointer root bases on non-range indexing (`sv[{ sv = b; 0 }]`, `(*p)[{ p = q; 0 }]`) without creating a `dest_v < src_v` temporary for `HIR_EXPR_RANGE` borrows.
    - Snapshots `base_expr` before `index_arg` in `Index.index` trait calls (`mb_build_index_special_expr`).
11. **Compound assignment (`AXS-SEM-044`) & indexed non-drop assignment (`AXS-SEM-043`) in `mir_build_stmt` (`HIR_STMT_ASSIGN`)**:
    - Recognizes HIR-desugared compound assignment (`place op= rhs`), evaluates `rhs` first (snapshotting `rhs` if `place` may write), evaluates `place` **once** left to right with bounds checks, and computes/stores via `mb_finish_binary_operands` (zero extra temps on `x += 1` / `x += y`).
    - Keeps AXS-SEM-043 drop-needing assignment intact; evaluates `rhs` before `place` for side-effecting indexed non-drop assignments (`a[i] = { i = 1; 77 }`).

## Verification (inside `build-snap-T428o/`, `-j 2`)
- **Snapshot base**: HEAD `d57010b` + 8 changed files of T428o; all 36 selfhost bundle generators regenerated cleanly (60 files).
- **Stage 2 + Stage 3 Fixed Point (`python tools/build_axiomc.py --out build --root . --stage 3 --opt both`)**:
  - Stage 1 (`axiom0 -> axiomc1`): `OK` (`35,144,704` bytes, `sha256=a5316db133c03a81...`)
  - `-O1` Fixed Point: **`FIXED-POINT (O1) OK`** — `sha256(axiomc2_O1) == sha256(axiomc3_O1) == 1169823d5bb9edb6ae3ca713d4bb4f0cef7df4e0397ea2b3c01ac5965578000a` (`9,443,328` bytes)
  - `-O0` Fixed Point: **`FIXED-POINT (O0) OK`** — `sha256(axiomc2_O0) == sha256(axiomc3_O0) == 725195c2bbc4c8d129e6509f491909a3d468aba4259244c18e01f9dfa04ec602` (`20,810,752` bytes)
  - Stage-0 Smoke Parity Guard: **`STAGE0-GUARD OK`** (6 smoke programs byte-identical)
- **Targeted + Regression + Selfhost (`--no-cache -j 2`)**:
  - `run/eval_order_operand_snapshot` (`core_motivating.ax`, `struct_method_index_compound.ax`, `async_await_snapshot.ax`, `panic_later_operand.ax`, `mir_no_spurious_temps.ax`): **13/13 PASS**, `WEAK-NATIVE 0`.
  - `run/slice_inclusive/qa_const_and_contexts.ax` + `link/dll/gnu_ld_run.test` + `run/eval_order_operand_snapshot` + `selfhost/mir` + `bundles_current`: **56/56 PASS**, `0 FAIL`, `WEAK-NATIVE 0`.
  - Golden MIR (`mir_no_spurious_temps.mir`): verified `call_pure(a, b)` (`f(a, b)`) and `add_pure(a, b)` (`a + b`) emit **0** extra temporaries, and `call_mutating()` (`f(z, { z = 9; 1 })`) emits **exactly 1** snapshot temporary (`_3 = copy _2`) before `_2 = const 9`.
  - `tests/opt*` codegen goldens: **0 changes, 0 failures** (verified both in targeted `--filter opt` run and full Tier-1 sweep).
- **Tier-1 Non-Selfhost Sweep (`build-snap-T428o/_workspaces/artifacts/t428o-tier1.json`)**:
  - `TOTAL 6779 PASS 6735 FAIL 0 SKIP 37 XFAIL 7`
  - `BASELINE OK` (`new_failures: []`, `FAIL count: 0`).
- **Architecture Check**:
  - `python tools/archcheck.py`: `252 files scanned, 0 violations`.
- **Hygiene** (verified from main repo root):
  - `taskctl.py changes T428o`: 0 `REFUSED`.
  - `harness_check.py`: `HARNESS OK`.

## Round 1 Fixes (QA Findings F1–F4)
All 4 findings reported in `_workspaces/reports/T428o-qa.md` were fixed in `compiler/mir/builder.ax` while keeping zero extra temporaries on pure expressions (`mir_no_spurious_temps.mir` unchanged and byte-identical) and preserving `selfhost/drop` and `selfhost/backend` parity:

1. **F1 — Non-`Copy` `move` operands materialized before later sibling expressions (`qa_move_before_later_expr_ui.ax`)**:
   - `mb_spill_operand_ty` now emits `MIR_OP_MOVE` (instead of `MIR_OP_COPY`) when `!mb_type_is_copy(view(*b), ty)`, so the move transitions the source place to `MOVED` at its evaluation point.
   - Added `mb_should_snapshot_op_before_expr`, `mb_should_snapshot_op_in_list`, `mb_sym_touches_local`, and `mb_expr_touches_local_or_deref` (+ block/list/field helpers) so a non-`Copy` operand is materialized before any later sibling expression that touches its root local or dereferences (e.g., `two(b, b.id + 1i64)` now properly rejects with `AX_MOVE_USE_AFTER_MOVE`).
   - Added `mb_expr_moves_local_or_deref` (+ block/list/field helpers), `mb_lvalue_may_write`, and `mb_op_is_immutable_copy_place` so pure expressions on disjoint locals (`State { active: next_active, last_event: last }`, `take(rack, 3, Pair { a: Res {}, n: 4 })`) and immutable `Copy` bindings (`repro_u64_div_rem.ax`) emit zero spurious temporaries.
2. **F2 — Out-of-declaration-order struct literal field evaluation/materialization (`qa_struct_ooo_move_after_copy_read.ax`, `qa_struct_ooo_use_after_move_ui.ax`)**:
   - Added `mb_struct_later_has_smaller_target` and updated `HIR_EXPR_STRUCT` so:
     - An earlier `Copy` field (`copied_id: b.id`) is snapshotted before a later field that moves its root local (`moved_box: b`), allowing `Out { copied_id: b.id, moved_box: b }` to compile and run cleanly in `interp`, `native`, and `native-O1`.
     - An earlier non-`Copy` field (`moved_box: b`) is materialized into a temporary before any later field that touches `b` or occupies an earlier declaration slot (`target_idx`), so `OutRev { moved_box: b, copied_id: b.id }` is properly rejected with `AX_MOVE_USE_AFTER_MOVE`.
3. **F3 — Indexed base snapshotting for projected/pointer slice-view bases and range-subslice view bases (`qa_index_base_and_deref_assign.ax`)**:
   - Split `mir_build_lvalue` into `mb_build_lvalue_inner(..., allow_range_base_temp)` + `mb_local_root_may_mutate`.
   - In `HIR_EXPR_INDEX` (`mb_build_lvalue_inner`): snapshots entire `Copy` slice-view bases (`h.sv[...]`, `(*psv)[...]`, `sv[...]`) into a temporary when `base_pl.proj_count > 0 || mb_local_root_may_mutate`; for non-range dereferenced bases (`(*p)[...]`, `(*h.p)[...]`, `(**pp)[...]`), snapshots the prefix before the last `MIR_PROJ_DEREF` and preserves trailing projections.
   - In `mb_build_index_special_expr` (`HIR_EXPR_RANGE`): for `Copy` slice views with writing range bounds when `dest` is a whole local (temp, or user/arg local untouched by `idx_arg_e` without jumps/await via `mb_expr_has_jump_or_await`), snapshots `base_pl` into `*dest` first (`*dest = copy base_pl; *dest = &(*dest)[start..end]`), preserving the pre-mutation slice view while satisfying `cap.ax`'s `dest_v < src_v` outlives check (`dest_v == src_v`).
4. **F4 — Non-drop `HIR_STMT_ASSIGN` RHS-before-LHS evaluation order without `l_has_idx` (`qa_index_base_and_deref_assign.ax`)**:
   - Added `mb_lhs_needs_rhs_first` (covering `HIR_EXPR_INDEX`, `UNOP_DEREF`, auto-deref `FIELD`/`TUPLE_INDEX` through `TY_PTR`/`TY_VIEW`/`TY_MUT_VIEW`, view-deref, closure view captures, and `@addr` statics, while leaving plain direct local/static field chains untouched).
   - Updated non-drop `HIR_STMT_ASSIGN` to evaluate and snapshot `rhs` before `lhs` whenever `mb_lhs_needs_rhs_first(st_l) && (mb_lvalue_may_write(st_l) || mb_expr_may_write(st_r))`, guarding `mir_build_lvalue` with `if !b.is_diverged` and preserving `MIR_OP_COPY` vs `MIR_OP_MOVE` via `mb_type_is_copy`.

## Verification (Round 1, inside `build-snap-T428o/`, `-j 2`)
- **Snapshot base**: HEAD `7a757b8` + 14 changed files of T428o; all 47 bundle generators regenerated cleanly (164 files, 1 retired).
- **Stage 2 + Stage 3 Fixed Point (`python tools/build_axiomc.py --out build --root . --opt both --stage 3`)**:
  - Stage 1 (`axiom0 -> axiomc1`): `OK` (`35,428,352` bytes, `sha256=844d2fabf5762acf`)
  - `-O1` Fixed Point: **`FIXED-POINT (O1) OK`** — `sha256(axiomc2_O1) == sha256(axiomc3_O1) == d7453d72a08e03d3ac6cdc8fcdec25b0d422ffd02d1f1be3f45290949205d4b4` (`9,516,032` bytes)
  - `-O0` Fixed Point: **`FIXED-POINT (O0) OK`** — `sha256(axiomc2_O0) == sha256(axiomc3_O0) == 5b576bdf92dabb6b0d3a6ebaf87c256147244106b1b5b644b8ce7d6b4b436aaa` (`20,905,472` bytes)
  - Stage-0 Smoke Parity Guard: **`STAGE0-GUARD OK`** (6 smoke programs byte-identical)
- **Targeted + QA + Backend Parity (`--no-cache -j 2 --verbose`)**:
  - `--filter run/eval_order_operand_snapshot --filter selfhost/backend/qa_backend_native.ax`: **`TOTAL 26 PASS 26 FAIL 0 SKIP 0 XFAIL 0`**, `WEAK-NATIVE 0` (all 5 QA tests `qa_adversarial_nested_and_closures.ax`, `qa_index_base_and_deref_assign.ax`, `qa_move_before_later_expr_ui.ax`, `qa_struct_ooo_move_after_copy_read.ax`, `qa_struct_ooo_use_after_move_ui.ax`, all 5 engineer tests including `mir_no_spurious_temps.ax`, and `qa_backend_native.ax` `[native]`/`[native-O1]` pass).
- **Opt + Selfhost/MIR + Bundles (`--no-cache -j 2`)**:
  - `--filter run/eval_order_operand_snapshot --filter opt --filter selfhost/mir --filter bundles_current`: **`TOTAL 409 PASS 409 FAIL 0 SKIP 0 XFAIL 0`**.
- **Taskgate (`tools/taskgate.py --task T428o ...`)**:
  - `TOTAL 639 PASS 635 FAIL 2 SKIP 2 XFAIL 0`, `WEAK-NATIVE 0` in own/changed tests, `archcheck: clean (252 files scanned, 0 violations)`, `smoke-check: OK`.
  - Both failing IDs are pre-existing at `HEAD 7a757b8` and unrelated to T428o:
    - `conformance/p11/e11_6_async_io/check_conformance_bundles.test`: `taskgroup_async_io.ax: does not exist` (retired by bundle regen from `051b977a T449b`).
    - `selfhost/stage1/stage1_bootstrap.test`: `check --json` mismatch on `tests/ui/resolve/ui_tests.ax` (verified unmodified HEAD cached compiler `axiomc2_O1_c283d79539649bd5.exe` produces the identical 6 diagnostics vs `axiom0`'s 5).
- **Tier-1 Non-Selfhost Sweep (`build-snap-T428o/_workspaces/artifacts/t428o-r1-tier1.json`)**:
  - `TOTAL 6831 PASS 6786 FAIL 1 SKIP 37 XFAIL 7` — the sole failure is the same pre-existing `conformance/p11/e11_6_async_io/check_conformance_bundles.test` (`0` T428o regressions).
- **Architecture Check**:
  - `python tools/archcheck.py`: `252 files scanned, 0 violations`.
- **Hygiene** (verified from main repo root):
  - `taskctl.py changes T428o`: 0 `REFUSED`.
  - `harness_check.py`: `HARNESS OK`.

## Files changed
- compiler/mir/builder.ax
- tests/run/eval_order_operand_snapshot/core_motivating.ax
- tests/run/eval_order_operand_snapshot/struct_method_index_compound.ax
- tests/run/eval_order_operand_snapshot/async_await_snapshot.ax
- tests/run/eval_order_operand_snapshot/panic_later_operand.ax
- tests/run/eval_order_operand_snapshot/mir_no_spurious_temps.ax
- tests/run/eval_order_operand_snapshot/mir_no_spurious_temps.mir

## Status
STATUS: COMPLETE round=1
