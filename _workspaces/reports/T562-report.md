# T562 report

## Summary
Implemented E14.3 generator syntax (`gen fn`, `yield`), HIR lowering, type checking, and live-across-`yield` ownership/capability/provenance/Send analysis per `spec/SPEC-62-generators.md` (`AXS-GEN-001`..`013`, `AXS-GEN-050`):
- **Diagnostics (`compiler/diag/code.ax`)**: Added `AX_GEN_YIELD_OUTSIDE_GEN` (326), `AX_GEN_SELF_BORROW_ACROSS_YIELD` (327), `AX_GEN_VIEW_ACROSS_YIELD` (328), `AX_GEN_RETURN_VALUE` (329), `AX_GEN_RECURSIVE` (330), and `AX_GEN_GPU_FORBIDDEN` (331) with canonical names and default messages.
- **AST & Parser (`compiler/syntax/ast.ax`, `compiler/syntax/parse.ax`)**: Added `EXPR_YIELD` and `AstItem.is_gen`. Recognized `gen` as a contextual function modifier (`gen fn`, combinable with `async`/`comptime`/`unsafe`/`extern`) without altering `TOK_*` constants or breaking existing identifiers/goldens, and parsed `TOK_KW_YIELD` (`yield <expr>`) as `EXPR_YIELD`. Kept AST dumps byte-identical for non-generator functions.
- **Resolver (`compiler/resolve/resolver.ax`)**: Resolved `EXPR_YIELD` inner expressions and added compiler-known generator return type heads `Yield<T>` / `Generator<T>` alongside `Vector`/`Mask` without altering `PRELUDE_24_IDX`.
- **HIR (`compiler/hir/hir.ax`, `compiler/hir/lower.ax`)**: Added `HIR_EXPR_YIELD`, `HirExpr.yield_id` (assigning deterministic sequential `YieldPointId` `1..K` per `gen fn`), and `HirItem.is_gen`. Preserved existing HIR dumps for non-generator functions.
- **Type Checker (`compiler/types/types.ax`, `compiler/types/check/items.ax`, `compiler/types/typeck.ax`)**:
  - Lowered `Yield<T>` / `Generator<T>` to `TY_COROUTINE` (unifying abstract `Yield<T>` with concrete `gen fn` `TY_COROUTINE`s of matching item type `T`, while keeping generators non-`Copy` by default).
  - Checked `gen fn` bodies against unit `()`, verified `yield <expr>` against the declared yielded item type `T`, rejected `yield` outside `gen fn` or inside nested closures (`AX_GEN_YIELD_OUTSIDE_GEN`), rejected `return <expr>` with value inside `gen fn` (`AX_GEN_RETURN_VALUE`), rejected `@gpu gen fn` (`AX_GEN_GPU_FORBIDDEN`), rejected `gen fn main` (`AX_TYPE_MAIN_SIGNATURE`), and detected direct/mutual unboxed generator recursion (`AX_GEN_RECURSIVE`).
  - Added generator `Send` verification in `verify_closure_at_boundary` (`tc_gen_type_is_send`) so capturing a generator with non-`Send` state across a `spawn` boundary is rejected (`AX_CONC_CAPTURE_NOT_SEND`).
- **Ownership & Live-Across-Yield Capability Analysis (`compiler/own/unsafe.ax`, `compiler/own/mod.ax`, `compiler/own/init.ax`)**:
  - Implemented `gen_check_file` and `gen_collect_live_state_types` in `compiler/own/unsafe.ax` (invoked from `unsafe_check` and `conc_type_satisfies_auto`).
  - Computes per-`YieldPointId` `LiveAcrossYield(k)` sets (including loop back-edges), tracks view provenance (`LOCAL`, `INPUT_VIEW`, `STATIC`, `TLS`, `EPHEMERAL`), rejects self-referential borrows across `yield` (`AX_GEN_SELF_BORROW_ACROSS_YIELD`), rejects escaping local/TLS/ephemeral views through or across `yield` (`AX_GEN_VIEW_ACROSS_YIELD`), allows views strictly between two `yield` points and input-view/static provenance, and tracks non-`Copy` moves across `yield` (`AX_MOVE_USE_AFTER_MOVE`).
  - In `compiler/own/init.ax`, skipped unlowered `_0` uninit checks on `gen fn` bodies (pending MIR state-machine lowering in T563) while keeping local ownership/init checks active.
- **UI Tests (`tests/ui/generators/`)**: Added 8 positive and negative UI tests covering `gen fn` / `yield`, `Yield<T>` / `Generator<T>`, views between yields, input-view/static provenance, `AX_GEN_YIELD_OUTSIDE_GEN`, `AX_GEN_SELF_BORROW_ACROSS_YIELD` (including `mut_view` and loop back-edges), `AX_GEN_VIEW_ACROSS_YIELD` (escaping local view and `@thread_local` view), `AX_GEN_RETURN_VALUE`, `AX_TYPE_MISMATCH`, `AX_GEN_RECURSIVE`, `AX_GEN_GPU_FORBIDDEN`, `AX_MOVE_USE_AFTER_MOVE`, and `AX_CONC_CAPTURE_NOT_SEND`.

## Files changed
- compiler/diag/code.ax
- compiler/hir/hir.ax
- compiler/hir/lower.ax
- compiler/own/init.ax
- compiler/own/mod.ax
- compiler/own/unsafe.ax
- compiler/resolve/resolver.ax
- compiler/syntax/ast.ax
- compiler/syntax/parse.ax
- compiler/types/check/items.ax
- compiler/types/typeck.ax
- compiler/types/types.ax
- tests/ui/generators/gen_basic_ok.ax
- tests/ui/generators/gen_not_send_err.ax
- tests/ui/generators/move_across_yield_err.ax
- tests/ui/generators/recursive_gen_and_gpu_err.ax
- tests/ui/generators/return_value_and_type_mismatch_err.ax
- tests/ui/generators/self_borrow_across_yield_err.ax
- tests/ui/generators/view_escape_across_yield_err.ax
- tests/ui/generators/yield_outside_gen_err.ax

## Tests
All built and run inside `build-snap-T562` against stage-3 fixed-point `build/axiomc2.exe`:
- `python tools/build_axiomc.py --stage 3 --out build`: `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == bfa3933b8bc7d08527ab563bb6951d4545a70b890310133ca57d7ca73d7bdb2a`, `STAGE0-GUARD OK`.
- `axtest.py --filter ui/generators`: `TOTAL 8 PASS 8 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`).
- `axtest.py --filter parse/`: `TOTAL 94 PASS 94 FAIL 0 SKIP 0 XFAIL 0`.
- `axtest.py --filter hir/`: `TOTAL 14 PASS 14 FAIL 0 SKIP 0 XFAIL 0`.
- `axtest.py --filter own/`: `TOTAL 48 PASS 48 FAIL 0 SKIP 0 XFAIL 0`.
- `axtest.py --filter selfhost/parse`: `TOTAL 12 PASS 12 FAIL 0 SKIP 0 XFAIL 0`.
- `axtest.py --filter selfhost/hir`: `TOTAL 4 PASS 4 FAIL 0 SKIP 0 XFAIL 0`.
- `axtest.py --filter selfhost/own`: `TOTAL 10 PASS 10 FAIL 0 SKIP 0 XFAIL 0`.
- `axtest.py --smoke`: `TOTAL 59 PASS 59 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`).
- `python tools/archcheck.py`: `272 files scanned, 0 violations`.
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T562`: exit 0 (21 files cleanly listed).
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`.

## Spec deviations
none

## Follow-ups
- T563 (`compiler/mir/gen_lower.ax`) will lower `gen fn` and `HIR_EXPR_YIELD` (`yield_id` `1..K`) into synthesized state-machine structs + `SwitchInt` dispatch + per-state `Drop` glue, and can then remove the temporary `body.async_lowered = true` bypass for unlowered `gen fn` bodies in `compiler/own/init.ax`.

## Round 1 (QA Fix Round)
Addressed all 4 findings from `_workspaces/reports/T562-qa.md` (Round 0):
- **F1 & F2 (`compiler/types/typeck.ax`)**: Replaced the flat top-level `tc_gen_block_is_send` scan with a full recursive HIR `LiveAcrossYield(k)` liveness pass (`TcGenLiveness`, `tc_gen_live_walk_expr`, `tc_gen_live_walk_block`) covering nested blocks (`if`/`while`/`loop`/`for`/`match`/block/unsafe/comptime) and loop back-edges. Now `tc_gen_type_is_send` checks `Send` on all captured parameters plus the exact union of `LiveAcrossYield(k)` locals — rejecting non-`Send` locals live across `yield` inside nested blocks (`qa_gen_send_nested_err.ax`) while accepting non-`Send` locals dead before `yield` (`qa_gen_send_liveness_ok.ax`).
- **F3 (`compiler/own/unsafe.ax`)**: Fixed nested-loop back-edge liveness in `gen_walk_expr` by extending `last_use_order` to `l_end` upon exiting each loop for every outer variable (`decl_order < l_start`) used inside `[l_start, l_end]`, preserving outer loop liveness across arbitrarily nested loops (`qa_gen_nested_loop_borrow_and_move_err.ax` `nested_loop_self_borrow`).
- **F4 (`compiler/own/unsafe.ax`)**: Added loop back-edge move detection in `gen_walk_expr` so moving an outer non-`Copy` local via `yield` inside a loop without reinitializing it emits `AX_MOVE_USE_AFTER_MOVE` (`qa_gen_nested_loop_borrow_and_move_err.ax` `loop_yield_move`). Also added `gen_walk_non_gen_fn_moves` in `gen_check_file` (when generator checks already emitted errors and `pipeline_stage_own` will return before `own_check_init_only`) so generator-value double-moves in non-`gen` functions in the same file remain diagnosed without duplicating `own_check_init_only` diagnostics.

### Round 1 Verification (in `build-snap-T562` with stage-3 fixed-point `build/axiomc2.exe`)
- `python tools/build_axiomc.py --stage 3 --out build`: `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 1a1ebb90779c4cf4935b6992b7baa3b4a18a132bacdf2b6c97fcff81af1a6512`, `STAGE0-GUARD OK`.
- `axtest.py --filter ui/generators --no-cache`: `TOTAL 12 PASS 12 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`, including all 4 QA regression tests).
- `axtest.py --filter parse/`: `TOTAL 94 PASS 94 FAIL 0 SKIP 0 XFAIL 0`.
- `axtest.py --filter hir/`: `TOTAL 14 PASS 14 FAIL 0 SKIP 0 XFAIL 0`.
- `axtest.py --filter own/`: `TOTAL 48 PASS 48 FAIL 0 SKIP 0 XFAIL 0`.
- `axtest.py --filter selfhost/parse`: `TOTAL 12 PASS 12 FAIL 0 SKIP 0 XFAIL 0`.
- `axtest.py --filter selfhost/hir`: `TOTAL 4 PASS 4 FAIL 0 SKIP 0 XFAIL 0`.
- `axtest.py --filter selfhost/own`: `TOTAL 10 PASS 10 FAIL 0 SKIP 0 XFAIL 0`.
- `axtest.py --smoke`: `TOTAL 59 PASS 59 FAIL 0 SKIP 0 XFAIL 0`.
- `python tools/archcheck.py`: `272 files scanned, 0 violations`.
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T562`: exit 0 (0 REFUSED, merges QA's 4 tests cleanly).
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`.

STATUS: COMPLETE round=1
