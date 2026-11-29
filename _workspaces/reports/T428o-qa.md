# T428o QA Gate Report

## Round 0

### Summary
Independent QA gate for **T428o** (`_workspaces/tasks/doing/T428o-fix-place-operands-read-at-use-not-at-evaluation-axs-sem-040.md`, report `_workspaces/reports/T428o-report.md`) inside `build-snap-T428o/` (base HEAD `99f29bda` + T428o change set).

- **Scope & hygiene**: Only `compiler/mir/builder.ax` and files under `tests/run/eval_order_operand_snapshot/` were modified by T428o (0 edits to `docs/`, `bootstrap/axiom0/`, or outside `paths:`/`locks:`). `harness_check.py`: `HARNESS OK`. `archcheck.py`: `252 files scanned, 0 violations`.
- **Stage 2/3 Build & Fixed Point** (`python -u tools/build_axiomc.py --out build --root . --opt both --stage 3` inside `build-snap-T428o/`):
  - `STAGE1 OK`: `axiomc1.exe` (`35,146,240` bytes, `sha256=bfd4cc7e909b4b71`)
  - **`FIXED-POINT (O1) OK`**: `sha256(axiomc2_O1) == sha256(axiomc3_O1) == 659941e0216e3d7e78b05745f76e88fda00baed59395ad7d36a4cba102f0155d` (`9,443,840` bytes)
  - **`FIXED-POINT (O0) OK`**: `sha256(axiomc2_O0) == sha256(axiomc3_O0) == 78ef0b0abd0a7d994adbcd7121ed1288ffbde56772b9ec861c5367176bb6aa9c` (`20,811,264` bytes)
  - **`STAGE0-GUARD OK`**: 6 smoke programs byte-identical (incl. `Xin chào thế giới`).
- **Golden MIR & existing tests**: `mir_no_spurious_temps.mir` confirms 0 extra temporaries on `f(a, b)` and `a + b`, and 1 snapshot temp on `f(z, { z = 9; 1 })`. All 5 engineer tests pass (`13/13 PASS`, `WEAK-NATIVE 0`). All `opt`, `selfhost/mir`, `selfhost/opt`, and `bundles_current` checks pass (`398/398 PASS` across non-QA-bug tests in `--filter run/eval_order_operand_snapshot --filter opt --filter selfhost/mir --filter bundles_current --no-cache -j 2`).
- **Live mutation spot-proof** (inside `build-snap-T428o/` on `tests/run/eval_order_operand_snapshot/qa_adversarial_nested_and_closures.ax`):
  - Mutated `// stdout:` `610 10` -> `999 10` -> `TOTAL 3 PASS 0 FAIL 3` (`interp`, `native`, `native-O1` all FAIL with exact byte-0 diff, `WEAK-NATIVE 0`).
  - Restored byte-identical (`sha256=7621A871A8530137B16D96BEEA3CAFB142504D7571E3452D4E5EF1C97B2A79D9`, matching main repo) -> `3/3 PASS` (`WEAK-NATIVE 0`).
- **Tier-1 non-selfhost sweep**: Deferred to Round 1 re-gate because Round 0 already fails on 4 concrete spec/soundness findings below (reproduced directly via `axtest.py` in `build-snap-T428o/`).

### Findings (FAIL)

#### F1 (Soundness / AXS-SEM-040 & T428o Scope): Non-Copy `move` operands are not materialized at their evaluation point before later non-writing sibling expressions, allowing use-after-move to compile with 0 errors
- **Location**: `compiler/mir/builder.ax:11268-11303` (`HIR_EXPR_CALL`), `11567-11789` (`HIR_EXPR_METHOD_CALL`), `8969-9008` (`HIR_EXPR_TUPLE`), `9162-9200` (`HIR_EXPR_ARRAY`), `8425-8459` (enum tuple variant), `9334-9391` (`HIR_EXPR_STRUCT`), `7482-7505` (`mb_build_binary_expr`).
- **Spec / Task requirement**:
  - `SPEC-03 AXS-SEM-040`: *"Operands, call arguments, array literal elements, tuple elements and struct literal fields (in the order written in the literal, not declaration order) are evaluated left to right, each completely (including its own side effects, **moves** and panics) before the next starts."*
  - `T428o Scope item 1`: *"A `move` operand is already a value transfer; **make sure a later operand cannot observe the moved-from place either**."*
- **Expected vs Actual**:
  - In `two(b, b.id + 1i64)` where `b: Boxed` (non-`Copy`, implements `Drop`), `arg0` (`b`) moves `b` before `arg1` (`b.id + 1i64`) starts, so `b.id` must be rejected with `AX_MOVE_USE_AFTER_MOVE`.
  - Actual: `mb_expr_may_write(b.id + 1i64)` returns `false`, so `arg0` (`copy _b`) is not materialized into a temp before `arg1` emits `_ov = overflows(copy (_b.0) + 1); _tmp = copy (_b.0) + 1;` into `curr_bb`. `compiler/own/init.ax` therefore visits `copy (_b.0)` **before** `two(copy _b, move _tmp)` moves `_b` and compiles with **0 errors** (exiting 42 at runtime instead of rejecting with `AX_MOVE_USE_AFTER_MOVE`).
- **Repro**: `tests/run/eval_order_operand_snapshot/qa_move_before_later_expr_ui.ax` (`FAIL: missing diagnostics: ERROR AX_MOVE_USE_AFTER_MOVE at line 23`).

#### F2 (AXS-SEM-040): Out-of-declaration-order struct literals invert ownership/move order — valid code falsely rejected (`F2a`) and invalid use-after-move silently accepted (`F2b`)
- **Location**: `compiler/mir/builder.ax:9331-9441` (`HIR_EXPR_STRUCT`) and `compiler/mir/builder.ax:1450` (`mb_expr_may_write` on `HIR_EXPR_PATH`).
- **Root cause**: `HIR_EXPR_STRUCT` lowers fields in source order (`pos_idx`) but stores their `MirOperand`s into `ops[target_idx]` (declaration order). Downstream `own_visit_rvalue` (`compiler/own/init.ax:491-500`), `drop_visit_rvalue` (`compiler/mir/drop.ax:1875-1884`), interpreter, and LIR iterate `rv.operands` in `target_idx` (declaration) order. Because `mb_expr_may_write` returns `false` on `HIR_EXPR_PATH` (`b`) and `HIR_EXPR_FIELD` (`b.id`), neither field is materialized at its source evaluation point.
- **Expected vs Actual**:
  - **F2a (Valid code falsely rejected)**: For `struct Out { moved_box: Boxed, copied_id: i64 }`, `Out { copied_id: b.id, moved_box: b }` evaluates `b.id` FIRST (while `b` is owned) and moves `b` SECOND. Actual: `ops = [_b, _b.0]`, so `own_visit_rvalue` moves `_b` first and rejects valid code with `error[AX_MOVE_USE_AFTER_MOVE]: use of moved value` at `b.id`.
  - **F2b (Invalid use-after-move silently accepted)**: For `struct OutRev { copied_id: i64, moved_box: Boxed }`, `OutRev { moved_box: b, copied_id: b.id }` moves `b` FIRST and reads `b.id` SECOND, so it must fail with `AX_MOVE_USE_AFTER_MOVE`. Actual: `ops = [_b.0, _b]`, so `own_visit_rvalue` reads `_b.0` before moving `_b` and compiles with **0 errors**.
- **Repros**:
  - `tests/run/eval_order_operand_snapshot/qa_struct_ooo_move_after_copy_read.ax` (`FAIL` in all 3 modes with bogus `AX_MOVE_USE_AFTER_MOVE` on line 47).
  - `tests/run/eval_order_operand_snapshot/qa_struct_ooo_use_after_move_ui.ax` (`FAIL: missing diagnostics: ERROR AX_MOVE_USE_AFTER_MOVE at line 25`).
- **Fix guidance**: For non-`Copy` place operands (`!mb_type_is_copy`) when a later sibling exists that can emit statements or reorder operands (or in out-of-order `HIR_EXPR_STRUCT`), materialize the move (and/or earlier place operands before a later move) into a fresh temp at its source evaluation point, while keeping `Copy` pure expressions (`f(a, b)`, `a + b`, `[x, y]`, declaration-order `Copy` structs) at 0 extra temps.

#### F3 (AXS-SEM-042 / AXS-SEM-047): `mir_build_lvalue` (`HIR_EXPR_INDEX`) fails to snapshot projected slice-view / pointer-to-slice-view bases (`F3a`) and slice-view range-subslice bases (`F3b`) before a mutating index/range
- **Location**: `compiler/mir/builder.ax:6392-6415` (`mir_build_lvalue`, `HIR_EXPR_INDEX`).
- **Root cause**:
  - **F3a**: Line 6396 restricts base snapshotting to `base_pl.proj_count == 0 || projs[0].kind == MIR_PROJ_DEREF`, and line 6401 requires `b_mut` on the root local. Consequently, a slice view held in a struct field (`h.sv[{ h.sv = b[0..4]; 0 }]`, where `projs[0]` is `MIR_PROJ_FIELD`) or behind an immutable raw pointer (`let psv: *mut view<[i64]>; (*psv)[{ *psv = b[0..4]; 1 }]`, where `b_mut == false` on `psv`) is not snapshotted before `idx_arg` mutates it.
  - **F3b**: Line 6392 skips `(*idx_arg).kind == HIR_EXPR_RANGE`, so `sv2[{ sv2 = b[0..1]; 1 }..3]` reads the mutated `sv2` (`len == 1`) instead of the `view<[i64]>` evaluated before the range bounds (`a[0..4]`, `len == 4`), panicking at runtime with `panic: index out of bounds` (`exit=101`). (A `Copy` fat-pointer `view<[T]>` can be copied into a temp without owning the underlying array, unlike an owned `[N]T` base.)
- **Expected vs Actual**:
  - `h.sv[{ h.sv = b[0..4]; 0 }]`: expected `10`, actual `91`.
  - `sv2[{ sv2 = b[0..1]; 1 }..3]`: expected slice `[20, 30]` (`len == 2`), actual `panic: index out of bounds` (`exit=101`).
- **Repro**: `tests/run/eval_order_operand_snapshot/qa_index_base_and_deref_assign.ax` (`FAIL` in all 3 modes with `exit code 101: panic: index out of bounds`).

#### F4 (AXS-SEM-043): Non-drop `HIR_STMT_ASSIGN` evaluates LHS `place` before `rhs` whenever LHS has no `HIR_EXPR_INDEX`
- **Location**: `compiler/mir/builder.ax:13171-13207` (`mir_build_stmt`, `HIR_STMT_ASSIGN` non-drop branch).
- **Root cause**: The RHS-first temporary path at lines 13186-13201 is gated on `l_has_idx`. When `st_l` has no `HIR_EXPR_INDEX` but contains a side-effecting place expression (`*get_slot(p, mut_view(x)) = x`) or a pointer/view dereference whose base pointer is mutated by a call on the RHS (`*p = redirect(mut_view(p), q)`), the `else` branch builds `lhs_pl` before `st_r` (and/or emits `MIR_TERM_CALL` directly into `*_p`).
- **Expected vs Actual** (under `SPEC-03 AXS-SEM-043`: step 1 evaluate `rhs`, step 2 evaluate `place`, step 4 store):
  - `*get_slot(pslot, mut_view(x)) = x` (where `x = 5` and `get_slot` sets `*x = 99`): expected `slot == 5, x == 99` (`5 99`); actual **`99 99`**.
  - `*p = redirect(mut_view(p), q)` (where `p = &mut a_cell (1)`, `q = &mut b_cell (2)`, `redirect` sets `*pp = q` and returns `77`): expected `a_cell == 1, b_cell == 77` (`1 77`); actual **`77 2`** in both `interp` and `native -O0`.
- **Repro**: `tests/run/eval_order_operand_snapshot/qa_index_base_and_deref_assign.ax` (section 2).

### Verification Evidence (inside `build-snap-T428o/`, `-j 2`)
- `python -u tools/build_axiomc.py --out build --root . --opt both --stage 3`: `BUILD-AXIOMC OK`, `FIXED-POINT (O1) OK` (`659941e0216e3d7e...`), `FIXED-POINT (O0) OK` (`78ef0b0abd0a7d99...`), `STAGE0-GUARD OK`.
- `python tools/archcheck.py`: `archcheck: 252 files scanned, 0 violations`.
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`.
- `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal --filter run/eval_order_operand_snapshot --no-cache -j 2 --verbose`: `TOTAL 24 PASS 16 FAIL 8 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0` (all 13 engineer tests + 3 modes of `qa_adversarial_nested_and_closures.ax` PASS; 8 FAILs are the 4 QA bug-repro tests for F1–F4).
- `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal --filter run/eval_order_operand_snapshot --filter opt --filter selfhost/mir --filter bundles_current --no-cache -j 2`: `398` non-bug-repro tests PASS (0 regressions in `opt`, `selfhost/mir`, `selfhost/opt`, `bundles_current`).

## Round 1

### Summary
Independent QA re-gate (round 1) for **T428o** inside `build-snap-T428o/` (base HEAD `7a757b8f` + T428o change set). All 4 Round 0 findings (F1–F4) are properly fixed with zero regressions and zero spurious temporaries on pure expressions.

- **Binary & Source Parity**:
  - `compiler/mir/builder.ax` is byte-identical between main repo and `build-snap-T428o/` (`sha256=C5A8645BC0773CCAF5D7B56A81B1F0F532229160519CD73311DF798DC018F46E`).
  - `build-snap-T428o/build/axiomc2.exe` matches engineer's `-O1` fixed-point binary (`sha256=D7453D72A08E03D3AC6CDC8FCDEC25B0D422FFD02D1F1BE3F45290949205D4B4`).
  - `mir_no_spurious_temps.mir` still confirms 0 extra temporaries on `f(a, b)` and `a + b`, and 1 snapshot temp (`_3 = copy _2`) on `f(z, { z = 9; 1 })`.
- **F1–F4 Disposition**:
  - **F1 (FIXED)**: `mb_spill_operand_ty` emits `MIR_OP_MOVE` for non-`Copy` types; `mb_should_snapshot_op_before_expr` / `mb_should_snapshot_op_in_list` materialize non-`Copy` operands before later siblings touching their root local or dereferencing. `qa_move_before_later_expr_ui.ax` PASS.
  - **F2 (FIXED)**: `mb_struct_later_has_smaller_target` + `HIR_EXPR_STRUCT` source-order snapshotting fixes both F2a (`qa_struct_ooo_move_after_copy_read.ax` PASS in `interp`/`native`/`native-O1`) and F2b (`qa_struct_ooo_use_after_move_ui.ax` PASS).
  - **F3 (FIXED)**: `mb_build_lvalue_inner` (`HIR_EXPR_INDEX`) and `mb_build_index_special_expr` (`HIR_EXPR_RANGE`) snapshot projected/pointer slice-view bases and range-subslice view bases while preserving `cap.ax` outlives validity. `qa_index_base_and_deref_assign.ax` section 1 PASS in all 3 modes.
  - **F4 (FIXED)**: `mb_lhs_needs_rhs_first` replaces `l_has_idx` gating on non-drop `HIR_STMT_ASSIGN` so deref / auto-deref / view-deref / closure-view LHS evaluates RHS first when side effects can interact. `qa_index_base_and_deref_assign.ax` section 2 PASS in all 3 modes.
- **Verification Evidence (inside `build-snap-T428o/`, `-j 2`)**:
  - `python tools/archcheck.py`: `archcheck: 252 files scanned, 0 violations`.
  - Targeted + QA F1–F4 + backend parity (`--filter run/eval_order_operand_snapshot --filter selfhost/backend/qa_backend_native --no-cache -j 2 --verbose`): **`TOTAL 26 PASS 26 FAIL 0 SKIP 0 XFAIL 0`**, **`WEAK-NATIVE 0`**.
  - Full targeted + `opt` + `selfhost/mir` + `bundles_current` (`--filter run/eval_order_operand_snapshot --filter selfhost/backend/qa_backend_native --filter opt --filter selfhost/mir --filter bundles_current --no-cache -j 2`): **`TOTAL 411 PASS 411 FAIL 0 SKIP 0 XFAIL 0`**.
  - **Live mutation spot-proof** (inside `build-snap-T428o/` on `tests/run/eval_order_operand_snapshot/qa_index_base_and_deref_assign.ax`):
    - Mutated `// stdout:` `10 91 ...` -> `999 91 ...` -> `TOTAL 3 PASS 0 FAIL 3` (`interp`, `native`, `native-O1` all FAIL with byte-0 diff, `WEAK-NATIVE 0`).
    - Restored byte-identical (`sha256=D9573DB9AAE927792398E139D04CEBC21AFCB2F5D0BDBF056CD4914EABC2C946`, matching main repo) -> `TOTAL 3 PASS 3 FAIL 0` (`WEAK-NATIVE 0`).
  - **Taskgate** (`python tools/taskgate.py --task T428o --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --json-out _workspaces/artifacts/taskgate-T428o-r1.json`):
    - `own`: `24/24 PASS`, `0 FAIL`, `WEAK-NATIVE 0`; `smoke`: `58/58 PASS`, `0 FAIL`; `total (dedup)`: `639` (`635 PASS, 2 FAIL, 2 SKIP, 0 XFAIL`), `archcheck: 0 violations`, `smoke-check: OK`.
    - Both failing IDs are confirmed 100% pre-existing on HEAD `7a757b8f` and unrelated to T428o:
      - `conformance/p11/e11_6_async_io/check_conformance_bundles.test` (`taskgroup_async_io.ax` retired by bundle regen from `051b977a T449b`).
      - `selfhost/stage1/stage1_bootstrap.test` (`tests/ui/resolve/ui_tests.ax` pre-existing check --json mismatch on HEAD).
    - Zero T428o regressions (also confirmed across 6,831 checks in `build-snap-T428o/_workspaces/artifacts/t428o-r1-tier1.json`).
  - **Hygiene (main repo root)**: `taskctl.py changes T428o`: 0 `REFUSED`; `harness_check.py`: `HARNESS OK`.

## Files changed
- tests/run/eval_order_operand_snapshot/qa_adversarial_nested_and_closures.ax
- tests/run/eval_order_operand_snapshot/qa_struct_ooo_move_after_copy_read.ax
- tests/run/eval_order_operand_snapshot/qa_index_base_and_deref_assign.ax
- tests/run/eval_order_operand_snapshot/qa_move_before_later_expr_ui.ax
- tests/run/eval_order_operand_snapshot/qa_struct_ooo_use_after_move_ui.ax

## Verdict
VERDICT: PASS round=1
