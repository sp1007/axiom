# T558r — E14.2 — `w = step(w)` in a closure can be called often and passed as `FnMut`

## Design (ADR-0070 D5)

Implemented the "own first, `mut_view` on trial only when needed" rule without any escape-list (`stay_closure`) or special-case exception:

1. **Open `FnMut` during typeck (`compiler/types/types.ax`, `compiler/types/check/exprs.ax`, `compiler/traits/solver.ax`)**:
   - Added `TypeInterner.captures_final: bool` (initialized to `false`, set to `true` at the end of `own_decide_captures`).
   - In `satisfies_callable_bound`, while `!ti.captures_final`, a `CAP_MOVE` capture whose lifted parameter has `is_mut == true` (the closure body assigns to the variable) stays open for `FnMut` so typeck does not reject `twice(|| { w = step(w); w.x })` before ownership decides final modes. `Fn` still rejects `CAP_MOVE` immediately (since `CAP_MUT_VIEW` never satisfies `Fn`).
   - In `finish_closure_item`, every lifted closure `HirItem` records its enclosing function (`cx.current_fn`) at `(fn_item as usize) | 5usize` in `Thir.expr_methods`.
   - In `own_decide_captures`, closures with a `CAP_MOVE && is_mut` capture are also registered in `once_raised` so `once_bound_lost` re-checks all generic bounds (including through structs/impls/`where` clauses) with `captures_final == true`.

2. **Own first, `mut_view` on trial (`compiler/own/unsafe.ax`)**:
   - `capture_set` keeps the strict ADR-0070 D1 guard (`CAP_MOVE` or `CAP_COPY -> CAP_VIEW` for non-`Copy`). Added `capture_set_trial` as the sole entry point permitted to transition `CAP_MOVE <-> CAP_MUT_VIEW` for mutated captures; every mode write calls `drop_needs_cache_reset(view(*env.thir))` (ADR-0070 D2).
   - `capture_try_refills` runs in `unsafe_check` immediately after `own_decide_captures` and `esc_init_index`:
     - Functions with no `CAP_MOVE && is_mut` closure pay zero cost (fast exit).
     - **Rule 1 (Own first):** For each enclosing function `F` with candidate closures, `refill_check_fn` runs all ordinary checks of `F` and all closures written inside `F` (`unsafe_check_item` including `once_check_use` / `esc_check_*` / `async_check_use` / concurrency checks, MIR `own_mark_returned_view_calls` + `own_check` with T558q Drop guards, and `gen_analyze_fn` if `is_gen`). If `F` has 0 errors under `CAP_MOVE`, `F` is finished and untouched.
     - **Rule 2 (Refill check on trial):** Only when `F` is refused under `CAP_MOVE`, `refill_find_captures` temporarily sets each candidate closure's `CAP_MOVE && is_mut` captures to `CAP_MUT_VIEW` and walks its MIR with `own_capture_moves` to find captures refilled on every path (recording `MOVED_BY_PANIC` under `--panic unwind` via `capture_note_unwind` so unwind stays refused until T558o).
     - **Rule 3 (Group trial + O(K log N) binary-search culprit removal):** All refillable closures of `F` are tried together first (1 trial when conflict-free). On conflict (`view_errs > 0`), binary search isolates and reverts each conflicting closure to `CAP_MOVE` in $O(\log N)$ trials. If 0 errors are reached, the surviving `CAP_MUT_VIEW` modes stay; otherwise all modes revert to `CAP_MOVE` and the normal pass reports the first error with T558i's help text.
     - Every trial clears `UnsafeChecker.once_clean` and `UnsafeChecker.esc_no_view_ty` so no stale type-level cache survives a mode change.

3. **General check completeness fixes (`compiler/own/cap.ax`, `compiler/own/init.ax`, `compiler/own/unsafe.ax`)**:
   - `compiler/own/cap.ax` (`capa_check_suspend`): at `MIR_TERM_SUSPEND` (`.await`), if the awaited future (`t.drop_place`) holds an active capability (view of a local of the `async fn`), emit `AX_ASYNC_VIEW_ACROSS_AWAIT` (closes the general self-referential awaited-future hole for both `|| w.x` and refilling closures).
   - `compiler/own/init.ax` (`rv_call_roots`, `rv_root_arg_type`, `rv_term_call_roots`):
     - Treat calls returning `TY_COROUTINE` (`async fn`) as borrowing from their view-containing arguments so a returned Future cannot outlive a captured local.
     - When `inst_v` still contains uninstantiated `TY_PARAM` (pre-monomorphization MIR during trial checks), fall back to the actual call destination and argument operand types for returned-view root and write-back detection.
   - `compiler/own/unsafe.ax` (`async_check_use`): at call sites of generic `async fn`s whose body contains `.await`, reject view-containing arguments with `AX_ASYNC_VIEW_ACROSS_AWAIT` before monomorphization (matching `verifier.ax`).

## Tests

- Restored unchanged from `_workspaces/parked/T558i-round2/new-files.tar`:
  `tests/run/closure_capture/{refill_arg,refill_fn_mut,refill_fn_mut_send,refill_in_thread,refill_paths,refill_stays,qa_fn_mut_refill,unwind_first_abort,caps_70_moved}.ax` (all 9 pass in interp and native `-O1`).
- Converted `tests/ui/closure_capture/refill_owned_err.ax` to `tests/run/closure_capture/refill_owned.ax`; removed temporary T558i Round-3 UI tests (`refill_owned_drop_err`, `refill_owned_fn_mut_err`) and obsolete Round-2 `stay_closure`-only UI tests (`refill_fn_value_err`, `refill_hidden_err`, `refill_pointer_err`).
- Updated `tests/ui/closure_capture/refill_slot_err.ax` (stored closure actually called after `drop(w)`) and `tests/ui/closure_capture/refill_unknown_callee_err.ax` (`async fn` with `.await` and trait method impl spawning a thread), and added `tests/ui/closure_capture/refill_returned_twice_err.ax` and `tests/ui/closure_capture/refill_drop_thread_twice_err.ax`.

## Checks (in `build-snap-T558r` on HEAD `bd5adae`)

| Check | Result |
|---|---|
| `build_axiomc.py --stage 3 --out build --cache-dir ..\_workspaces\artifacts\compiler-cache` | `FIXED-POINT (O1) OK` (`sha256=1e88271229fb99da0c2bd9a20e2b6dc7d473997f7fec3f8db1146a7ea1f090b6`, 11383296 bytes, `peak_ws=968.9MB`), `STAGE0-GUARD OK`, `BUILD-AXIOMC OK` |
| `axtest.py` targeted (`run/closure_capture ui/closure_capture ui/thread_capture_escape run/thread_capture_escape ui/drop_uses_view run/drop_uses_view selfhost/own_mir_verify run/async ui/async`) | `TOTAL 720 PASS 720 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0` |
| `axtest.py --smoke` | `TOTAL 60 PASS 60 FAIL 0 SKIP 0 XFAIL 0` |
| 80 refilling closures (`perf80.ax` / `perfc80.ax`) | `perf80.ax`: **0.296 s** (limit < 3 s); `perfc80.ax`: **0.781 s** (limit < 10 s) |
| Differential fuzzing (wrappers, closures, threads, scoped threads, Drop guards, Drop-spawns-thread, `async fn`/`.await`) vs HEAD `axiomc2_O1_11a52d3c1a968d6b.exe` | 4,000 programs (`seeds 2000..6000`) by `check` + interpreter, 300 native (`-O0` and `-O1`): **0 findings** (`OK_BOTH=1700`, `OK_NEW=676`, `REFUSED=1624`, 0 regressions, 0 HEAD output diffs, 0 unbalanced drops, 0 reads of dropped values, 0 ICEs/verifier errors) |
| `python tools/archcheck.py` | `293 files scanned, 0 violations` |

## Round 1 (QA fix round)

Addressed all 3 soundness findings from `_workspaces/reports/T558r-qa.md` (keeping all 4 QA regression tests untouched):

1. **F1 (`qa_refill_async_hold_err.ax` — view-capturing / refilling closure live across `.await`)**:
   - `compiler/own/cap.ax` (`capa_check_suspend`): extended `MIR_TERM_SUSPEND` capability check to inspect all active capability holders live across `.await` (`capa_live_after` or `cap_guard_live`), not only `t.drop_place`, reporting `AX_ASYNC_VIEW_ACROSS_AWAIT`.
   - `compiler/own/unsafe.ax` (`unsafe_check`): added a post-loop pass over `async fn` bodies with `.await` (isolating `sink.errors` per function so multiple `async fn`s in the same file all report their diagnostics before `session_lower_all_async` short-circuits).
   - Updated `tests/run/closure_capture/in_async.ax` and `tests/run/closure_capture/caps_81_paths.ax` where pre-existing tests created a plain view closure before `.await` and called it after `.await` (now properly rejected as a live view across `.await`).
2. **F2 (`qa_refill_async_no_await_err.ax` — generic `async fn` without `.await`, awaited directly or via struct field)**:
   - `compiler/own/init.ax` (`rv_term_call_roots`, `own_mark_returned_view_calls`): triggered operand-type root fallback whenever `inst_v` returns `TY_COROUTINE` (even when its output type is concrete, e.g. `i32`), and marked projected `USE`/`AGGREGATE` operands of `TY_COROUTINE` type so view capabilities propagate through struct fields (`Holder { f: no_await(c) }; h.f.await`).
   - `compiler/own/cap.ax` (`capa_check_suspend`): removed the `t.drop_place.proj_count != 0` early return so projected awaits (`h.f.await`) are checked against `t.drop_place.local.v`.
3. **F3 (`qa_struct_fnmut_bound_err.ax` — struct/enum `FnMut` bound bypass)**:
   - `compiler/own/unsafe.ax` (`once_check_type_bounds`): re-checks callable bounds on generic struct/enum instantiations (`HIR_EXPR_STRUCT` and `HIR_EXPR_CALL` constructors) once `captures_final == true`, both in `refill_check_fn` and in the final `unsafe_check` pass.

### Checks (Round 1, in `build-snap-T558r` on HEAD `0508eb2`)

| Check | Result |
|---|---|
| `build_axiomc.py --stage 3 --out build --cache-dir ..\_workspaces\artifacts\compiler-cache` | `FIXED-POINT (O1) OK` (`sha256=b03d48b1f6565e39ebc6fc760177dd27dd21201fd0ba6d02a6d2a953deaba953`, 9787904 bytes, `peak_ws=971.6MB`), `STAGE0-GUARD OK`, `BUILD-AXIOMC OK` |
| `axtest.py` targeted (`ui/closure_capture run/closure_capture ui/thread_capture_escape run/thread_capture_escape ui/drop_uses_view run/drop_uses_view run/async ui/async selfhost/own_mir_verify`, incl. all 4 QA `qa_*.ax` tests) | `TOTAL 724 PASS 724 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0` |
| `axtest.py --smoke` | `TOTAL 57 PASS 57 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0` |
| `python tools/archcheck.py` | `293 files scanned, 0 violations` |

## Files changed

- _workspaces/reports/T558r-report.md
- compiler/own/cap.ax
- compiler/own/init.ax
- compiler/own/unsafe.ax
- compiler/traits/solver.ax
- compiler/types/check/exprs.ax
- compiler/types/types.ax
- tests/run/closure_capture/caps_70_moved.ax
- tests/run/closure_capture/caps_81_paths.ax
- tests/run/closure_capture/in_async.ax
- tests/run/closure_capture/qa_fn_mut_refill.ax
- tests/run/closure_capture/refill_arg.ax
- tests/run/closure_capture/refill_fn_mut.ax
- tests/run/closure_capture/refill_fn_mut_send.ax
- tests/run/closure_capture/refill_in_thread.ax
- tests/run/closure_capture/refill_owned.ax
- tests/run/closure_capture/refill_paths.ax
- tests/run/closure_capture/refill_stays.ax
- tests/run/closure_capture/unwind_first_abort.ax
- tests/ui/closure_capture/refill_drop_thread_twice_err.ax
- tests/ui/closure_capture/refill_fn_value_err.ax
- tests/ui/closure_capture/refill_hidden_err.ax
- tests/ui/closure_capture/refill_owned_drop_err.ax
- tests/ui/closure_capture/refill_owned_err.ax
- tests/ui/closure_capture/refill_owned_fn_mut_err.ax
- tests/ui/closure_capture/refill_pointer_err.ax
- tests/ui/closure_capture/refill_returned_twice_err.ax
- tests/ui/closure_capture/refill_slot_err.ax
- tests/ui/closure_capture/refill_unknown_callee_err.ax

STATUS: COMPLETE round=1
