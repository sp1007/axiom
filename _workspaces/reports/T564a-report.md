# T564a report — round 1

## What was done
- **`flatten` over a generator of generators (`Yield<Yield<T>>`)**:
  - Added `tc_gen_collect_yield_block` (`compiler/types/check/exprs.ax`) and `tc_gen_abstract_yield_depth` / `tc_refine_gen_abstract_yield` (`compiler/types/check/items.ax`). When a `gen fn` is annotated with an abstract inner generator type (`-> Yield<Yield<T>>`), Pass 2a checks such generators (innermost nesting depth first, before their callers) and refines the generator's yielded type to the concrete inner generator state machine (`TY_COROUTINE` with `def != null`) when all `yield` expressions produce one concrete generator type. This lets `Flatten<GenState_gg, GenState_g>` dispatch `next` statically and run per-state `Drop` cleanup with zero heap allocation.
  - When a `gen fn` annotated `-> Yield<Yield<T>>` yields two distinct concrete generator functions, `tc_gen_collect_yield_expr` rejects the conflicting `yield` in the type checker with `AX_TYPE_MISMATCH` and a `help` message guiding the user to yield a single generator function or delegate with `for item in inner() { yield item }`.
  - Updated `compiler/traits/solver.ax` (`satisfies_trait_bound` and `report_unsatisfied_bound_or_conc`) so abstract `Yield<T>` (`def == 0`) no longer satisfies `Iterator` and instead emits `AX_TRAIT_UNSATISFIED_BOUND` with a `help` message explaining what to write instead (never reaching the linker).
  - Updated `compiler/types/check/patterns.ax` (`desugar_for`) so `for x in g` on an abstract `Yield<T>` parameter is rejected in the type checker with `AX_TYPE_MISMATCH` and guidance to iterate a concrete `gen fn` call or use `<I: Iterator<Item = T>>`.
  - Made `tc_lit_sv` and `tc_report_help` `pub fn` in `compiler/types/check/calls.ax`.
- **Capturing `Fn`/`FnMut` closures in `std.iter` adapters**:
  - Generalized `Map<I, F, A, B>`, `map`, `Filter<I, F, A>`, `filter`, and `fold` in `std/iter/iter.ax` from `fn(...) -> ...` to generic `F: FnMut<...>` held by value (zero heap allocation; supports function pointers, non-capturing closures, `Fn` and `FnMut` capturing closures; captured droppable values are dropped once).
  - Fixed `HIR_EXPR_CALL` callee snapshotting in `compiler/mir/lower/control.ax`: do not spill `TY_CLOSURE` or `TY_PARAM` callees into a temporary via `mb_spill_operand_ty` before argument evaluation, which previously turned `(self.f)(v)` inside `mut_view<Map<...>>` / `mut_view<Filter<...>>` into an illegal move out of `mut_view` (`AX_MOVE_OUT_OF_PLACE`).
- **Post-`-O1` MIR drop-flag verifier fix**:
  - Updated `verify_mir_drop_flags` in `compiler/verify/verifier.ax` to skip inlined callee tail locals (which carry non-zero `name` or `span.file`) when locating drop-flag locals. Round 1 (QA FAIL): removed the round-0 exemption that skipped `AX_VERIFY_UNINIT_USE` for unread drop flags — it weakened the verifier and broke `selfhost/verify/qa_verify_mir` unit `rc_df_uninit`; with the inlined-tail fix alone every drop flag again requires `bb0` initialization and the iter_gen tests still pass.
- **Tests added**:
  - `tests/run/iter_gen/flatten_gen_i32.ax` (from `_workspaces/reports/T564a/flat_i32.ax`)
  - `tests/run/iter_gen/flatten_gen_struct.ax` (from `_workspaces/reports/T564a/flat_plain_struct.ax`)
  - `tests/run/iter_gen/flatten_gen_drop.ax` (from `_workspaces/reports/T564a/flat.ax`)
  - `tests/run/iter_gen/capturing_closures.ax` (covers `clos.ax` plus `Fn`/`FnMut` in `map`/`filter`/`fold` and single-drop of captured droppable values)
  - `tests/run/iter_gen/adapter_drop_order.ax` (from `_workspaces/reports/T564a/own.ax`)
  - `tests/ui/iter_gen/flatten_mixed_gens_err.ax` (typeck rejection of mixed inner generators)
  - `tests/ui/iter_gen/flatten_empty_abstract_gen_err.ax` (typeck rejection of empty abstract `Yield<Yield<T>>` in `flatten`)
  - `tests/ui/iter_gen/for_abstract_yield_param_err.ax` (typeck rejection of `for x in g` on abstract `Yield<T>`)

## Verified (snapshot `build-snap-T564a`, Windows)
- `python tools/axiom0_parse_check.py --root build-snap-T564a`: `AXIOM0-PARSE OK: axiom0 reads the Windows compiler bundle`.
- `python tools/build_axiomc.py --stage 3`: `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 60d7f86b95735d86e36243aa6b0a2abc8ec79f44efd4a1c4068735aec76ab65b` (8519168 bytes), `STAGE0-GUARD OK`.
- `tests/run/iter_gen` + `tests/ui/iter_gen`: `TOTAL 30 PASS 30 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0` (all 9 run tests pass interp + native `-O0` + native `-O1` with exact stdout; all 3 UI tests pass).
- `tests/run/generators` + `tests/ui/generators` + `tests/run/closure_capture` + `tests/run/closure_forms`: `TOTAL 394 PASS 394 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`.
- `--smoke`: `TOTAL 61 PASS 61 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`.
- `tools/archcheck.py` (in snapshot): `535 files scanned, 0 violations`.
- Not verified: Linux leg (Windows host); full `taskgate.py` (QA stage).
- Old tests changed: none. Windows-only list, goldens, baselines, thresholds: none changed.

## Files changed
- compiler/mir/lower/control.ax
- compiler/traits/solver.ax
- compiler/types/check/calls.ax
- compiler/types/check/exprs.ax
- compiler/types/check/items.ax
- compiler/types/check/patterns.ax
- compiler/verify/verifier.ax
- std/iter/iter.ax
- tests/run/iter_gen/adapter_drop_order.ax
- tests/run/iter_gen/capturing_closures.ax
- tests/run/iter_gen/flatten_gen_drop.ax
- tests/run/iter_gen/flatten_gen_i32.ax
- tests/run/iter_gen/flatten_gen_struct.ax
- tests/ui/iter_gen/flatten_empty_abstract_gen_err.ax
- tests/ui/iter_gen/flatten_mixed_gens_err.ax
- tests/ui/iter_gen/for_abstract_yield_param_err.ax
- tests/run/iter_gen/qa_nested_and_capture_edge.ax
- tests/ui/iter_gen/qa_fnonce_in_adapters_err.ax
- _workspaces/reports/T564a-report.md

## Verified round 1 (snapshot `build-snap-T564a`, Linux, `-j 2`)
- Build stage-3: FIXED-POINT (O1) OK sha256 `87c5910a838bfd483797a54c769b01699607b40d600d53d2089f5a7e2ed5f3cc` (8877184 bytes).
- Targeted `--no-cache` `run/iter_gen ui/iter_gen selfhost/verify/qa_verify_mir run/closure_capture run/closure_forms ui/closure_forms run/thread_capture_escape ui/move_out_view std/thread run/derive_bodies selfhost/own_mir_verify selfhost/interp_opt`: TOTAL 480 PASS 446 FAIL 0 SKIP 34 windows-only, WEAK-NATIVE 0.
- Smoke: TOTAL 58 PASS 53 FAIL 0 SKIP 5 windows-only. archcheck 536 files, 0 violations. `axiom0_parse_check`: OK.
- Not verified: Windows leg / `axiom0 build` bundle (CI decides); skipped windows-only tests are not PASS.
- Old tests changed: none. Goldens/baselines/thresholds: none changed.

STATUS: COMPLETE round=1
