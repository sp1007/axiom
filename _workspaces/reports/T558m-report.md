# T558m report

## Summary
Implemented post-capture-decision escaping-view verification in `compiler/own/unsafe.ax` (`SPEC-30 AXS-CONC-023`, `SPEC-32`, `SPEC-10`, `REQ-OWNER-014`), closing all safe-code use-after-free paths where a closure holding a `view` or `mut_view` capture reaches an unscoped thread/task/fiber/channel or outlives a local declared inside `std.thread.scope`:

1. **Baseline reproduction**: Confirmed on HEAD (`axiomc2_O0_5675780520b08904.exe`) that all five repros in `_workspaces/parked/arch-findings-1225/` (`g2_gend_read.ax`, `g2_gen_let.ax`, `g2_gen_mut.ax`, `g6_let_inner.ax`, `g6_mut_inner.ax`) exited 0 (accepted).
2. **Post-capture-decision escape-parameter analysis (`esc_fn_mask`, `esc_drop_mask`, `esc_check_use`)**:
   - Runs in `unsafe_check` strictly after `own_decide_captures` so all closure capture modes (`CAP_VIEW`, `CAP_MUT_VIEW`, `CAP_MOVE`, `CAP_COPY`) are final.
   - Classifies direct boundary sinks (`esc_classify_sink_call`): `std.thread.spawn`, `Builder.spawn`, `Executor.spawn`, `LocalExecutor.spawn_local`, `TaskGroup.spawn`, `Fiber.spawn`, `FiberScheduler.spawn`, `Sender.send` / `UnboundedSender.send` / `AsyncSender.send`, `@lang("spawn")`, and scoped `Scope.spawn`.
   - Computes per-function memoized type-parameter escape masks (`esc_cache` for unscoped, `esc_scoped_cache` for scoped) tracking which generic type parameters (and trait `Self` via `ESC_SELF_BIT`) flow into any boundary sink directly, transitively across chained generic functions, through struct fields, tuples, `Option`, `Box<F>` (`TY_PTR` / type args), trait method impls (both concrete impl calls and generic `T: Trait` dispatch), and `Drop` impls (`esc_drop_mask` / `esc_type_drop_params`).
   - Pre-indexes impl/trait parents (`esc_parents`) and `Drop` impls (`esc_drop_impls`) in a single O(N) pass (`esc_init_index`), short-circuits non-generic functions and files with no escaping `Drop` impl in O(1), and guards recursive types (such as compiler AST/HIR structs) with a per-walk visited set (`[64]u32`) plus persistent `esc_no_view_ty` / `esc_no_param_ty` caches.
   - At concrete call sites (`esc_check_use`), direct boundary calls (`esc_check_direct_sink`), and `Drop`-guard constructions/bindings/assignments (`esc_check_drop_*`), checks whether any concrete escaping type contains a view (`TY_VIEW`, `TY_MUT_VIEW`, `TY_CLOSURE` with `CAP_VIEW`/`CAP_MUT_VIEW`, or `TY_COROUTINE` capturing a view parameter) and reports `AX_CONC_ESCAPING_VIEW` at the caller naming the captured variable with actionable help ("move or clone `<var>` into the closure, or declare `<var>` before `scope`").
3. **Scoped threads (`std.thread.scope`)**:
   - Tracks locals declared inside any closure or function taking `view<Scope>` (`esc_scope_locals`).
   - Rejects `s.spawn(...)` and generic helpers calling `s.spawn` whenever a closure captures an inner local by `CAP_VIEW`/`CAP_MUT_VIEW` or captures a `view`/`mut_view` whose `ConcBind.region.root_sym` is an inner local, while continuing to allow views and disjoint `mut_view`s rooted in variables declared before `scope` (as well as moved/Copy inner locals).
4. **Async tasks, channels, and `static mut` / global stores**:
   - Async `Future` (`TY_COROUTINE`) parameters containing views are now caught by `esc_type_find_view` at `Executor.spawn` / `TaskGroup.spawn` / `LocalExecutor.spawn_local` (directly and via generic helpers; tested in `async_task_view_err.ax`).
   - Channel sends (`Sender.send`, `UnboundedSender.send`, `AsyncSender.send`) are treated as unscoped boundaries (tested in `channel_send_err.ax` and `channel_move_ok.ax`).
   - Note on `static mut` / global stores: Axiom has no `dyn` trait objects (`TY_DYN`) and `static` items require explicit concrete types, so anonymous closures (`TY_CLOSURE`) cannot be stored directly in a `static` / `static mut` without `unsafe` raw-pointer erasure; safe access to `static mut` is already rejected by `AX_CONC_UNSYNC_STATIC`.
   - Note on `Fiber.new` vs `Fiber.spawn` / `FiberScheduler.spawn`: `Fiber.new` returns a stack-local `Fiber` used with local `mut_view` borrows in existing `tests/std/fiber/qa_fiber_nested3.ax`, so only `Fiber.spawn` and `FiberScheduler.spawn` are marked as unscoped boundaries.

## Files changed
- compiler/own/unsafe.ax
- tests/ui/thread_capture_escape/gen_read_err.ax
- tests/ui/thread_capture_escape/gen_let_refill_err.ax
- tests/ui/thread_capture_escape/gen_mut_err.ax
- tests/ui/thread_capture_escape/gen_two_hop_err.ax
- tests/ui/thread_capture_escape/containers_err.ax
- tests/ui/thread_capture_escape/trait_method_err.ax
- tests/ui/thread_capture_escape/drop_guard_local_err.ax
- tests/ui/thread_capture_escape/drop_guard_containers_err.ax
- tests/ui/thread_capture_escape/scope_inner_let_err.ax
- tests/ui/thread_capture_escape/scope_inner_mut_err.ax
- tests/ui/thread_capture_escape/scope_inner_view_and_gen_err.ax
- tests/ui/thread_capture_escape/channel_send_err.ax
- tests/ui/thread_capture_escape/async_task_view_err.ax
- tests/run/thread_capture_escape/gen_move_and_copy_ok.ax
- tests/run/thread_capture_escape/scope_outer_view_ok.ax
- tests/run/thread_capture_escape/channel_move_ok.ax

## Tests
All built and verified in `build-snap-T558m/`:
- `python ../.claude/skills/axiom-tasks/scripts/build_locked.py -- python tools/build_axiomc.py --stage 3 --out build`:
  - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 27b759d560b7126efef8941f58be4f99051d4c4dc194be266b93ca26087f46eb`
  - `STAGE0-GUARD OK`, `BUILD-AXIOMC OK`
- All 5 repros (`_workspaces/parked/arch-findings-1225/g2_*.ax`, `g6_*.ax`) rejected with `AX_CONC_ESCAPING_VIEW` naming `w` at the caller; `tests/run/closure_capture/qa_drop_starts_thread.ax` accepted (exit 0).
- `python tools/axtest.py --compiler build/axiomc2.exe --no-cache --filter thread_capture_escape --verbose`:
  - `TOTAL 22 PASS 22 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`
- Targeted existing suites + `--smoke` (in `build-snap-T558m/`):
  - `ui/closure_capture`: 84/84 PASS
  - `run/closure_capture`: 264/264 PASS
  - `ui/drop_uses_view`: 28/28 PASS
  - `run/drop_uses_view`: 15/15 PASS
  - `std/thread`: 24/24 PASS
  - `run/concurrency`: 61/61 PASS
  - `ui/concurrency`: 34/34 PASS
  - `std/fiber`: 96/96 PASS
  - `std/channel`: 27/27 PASS
  - `std/async`: 262/262 PASS
  - `selfhost/own_mir_verify`: 6/6 PASS
  - `--smoke`: 61/61 PASS
- `python tools/archcheck.py`: `292 files scanned, 0 violations`
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T558m`: exit 0, 0 REFUSED
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`

## Spec deviations
none

## Follow-ups
none (when `dyn` trait objects are added in a future phase, `esc_type_find_view` should also reject non-`'static` `dyn` coercion into unscoped boundaries or globals).

## Round 1
Fixed all 5 soundness findings from `_workspaces/reports/T558m-qa.md` in `compiler/own/unsafe.ax`:
1. **Finding 1 (`qa_trait_param_escape_err.ax`) — Trait-level generic type parameter escaping through `T: Trait<F>`**:
   - Added `esc_hir_type_params` and updated `esc_fn_mask` trait-impl aggregation to map impl-level generic parameters (`0..imp_p_n`) referenced in `(*it).trait_path`'s generic arguments onto the corresponding trait parameter bits (`0..tr_p_n`).
2. **Finding 2 (`qa_mutual_rec_escape_err.ax`) — Mutual recursion cycle caching**:
   - Added `esc_cycle_hit` and `esc_fn_depth` to `UnsafeChecker`. `esc_fn_mask` now runs a fixed-point loop at the cycle root (`esc_fn_depth == 0`) while keeping `mask | ESC_IN_PROGRESS_BIT` in the cache, and clears non-root nodes that depended on an `ESC_IN_PROGRESS_BIT` ancestor instead of committing `0 | ESC_DONE_BIT`.
3. **Finding 3 (`qa_indirect_spawn_fnval_err.ax`) — Direct sink passed as a function value**:
   - Added `esc_def_sink_kind` and `esc_fn_direct_sink_mask` so `esc_fn_mask` returns the escaping parameter mask for direct sinks (`std.thread.spawn`, `Builder.spawn`, `Executor.spawn`, `LocalExecutor.spawn_local`, `TaskGroup.spawn`, `Fiber.spawn`, `FiberScheduler.spawn`, `Sender.send`, `UnboundedSender.send`, `AsyncSender.send`, `Scope.spawn`, `@lang("spawn")`), catching `indirect(spawn, || w.x)` and similar higher-order uses.
4. **Finding 4 (`qa_drop_enum_temp_err.ax`) — `Drop` impl on an `enum` (temporary, generic drop, helper return)**:
   - Extended `unsafe_check_expr` (`esc_check_drop_expr`) and `esc_scan_expr` (`esc_type_drop_params`) to cover `HIR_EXPR_CALL`, `HIR_EXPR_METHOD_CALL`, `HIR_EXPR_TUPLE`, and `HIR_EXPR_ARRAY` in addition to `HIR_EXPR_STRUCT` (all O(1) skipped when `!c.esc_any_drop_escape && !c.esc_drop_prepass`).
5. **Finding 5 (`qa_scope_compound_and_reassign_err.ax`) — Scoped compound views & reassigned `mut` views**:
   - Changed `esc_type_find_view_rec` to reject `TY_VIEW` / `TY_MUT_VIEW` reached inside compound containers (`tuple`, `struct`, `enum`, `array`, `Box`) in scoped mode as well as unscoped mode, while preserving proven-outer direct view bindings and non-tainted outer bindings.
   - Added `esc_scope_tainted` (`PtrU32Map`) and `esc_record_scope_assign` on `HIR_STMT_ASSIGN` inside `scope` so reassigning a `mut` view binding (`r = view(w)`) taints `r` with `w` and is rejected at `s.spawn`.

### Round 1 verification (in `build-snap-T558m/`)
- `python ../.claude/skills/axiom-tasks/scripts/build_locked.py -- python tools/build_axiomc.py --stage 3 --out build`:
  - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 08eaed4f14e972a74e81008e9cb78d60448149f6876f259d230d9bbd4f741add`
  - `STAGE0-GUARD OK`, `BUILD-AXIOMC OK`
- `python tools/axtest.py --compiler build/axiomc2.exe --no-cache --filter thread_capture_escape --verbose`:
  - `TOTAL 27 PASS 27 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0` (all 5 `qa_*.ax` tests pass)
- Targeted existing suites + `--smoke`:
  - `ui/closure_capture` 84/84, `run/closure_capture` 264/264, `ui/drop_uses_view` 28/28, `run/drop_uses_view` 15/15, `std/thread` 24/24, `run/concurrency` 61/61, `ui/concurrency` 34/34, `std/fiber` 96/96, `std/channel` 27/27, `std/async` 262/262, `selfhost/own_mir_verify` 6/6, `--smoke` 59/59 (`WEAK-NATIVE 0`).
- `python tools/archcheck.py`: `292 files scanned, 0 violations`
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T558m`: exit 0, 0 REFUSED

STATUS: COMPLETE round=1
