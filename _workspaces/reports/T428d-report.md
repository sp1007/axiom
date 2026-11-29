# T428d Report — Correct and mode-independent Send checking for spawned futures

## Summary
Fixed all four architect rules (`REQ-ASY-042`, `REQ-ASY-092`) without special-casing `TaskGroup`, `SocketAddr`, or `std` modules, converted `tests/conformance/p11/e11_6_async_io/taskgroup_async_io.ax` into a plain live-std run test (retiring its bundle generator and adding in-place unbundling support + selftest to the task harness), and added comprehensive UI and multi-mode run regressions with cross-mode diagnostic parity.

## HEAD Repro Failures (Observed Before Fix on `build-snap-T428d/build/axiomc2.exe`, HEAD `17ba3801`, `sha256=b5a8ff1e3e54247c...`)
1. **F3 (`TaskGroup.spawn` with live `--std-root std`)**:
   - `async fn five(a: i64) -> i64 { a }` + `g.spawn(view(exec), five(5i64))` -> `error[AX_CONC_CAPTURE_NOT_SEND]` at `<std>/async/group.ax:285:47` (`exec.spawn(fut)`) in `check`, `run --interp`, and `build`.
2. **F7 (`SleepFuture` across `.await` & mode divergence)**:
   - `async fn hold_sleep() -> i64 { sleep_ms(1u64).await; 7i64 }` spawned on `Executor`:
     - `check` & `build`: `error[AX_ASYNC_FUTURE_NOT_SEND]: Future is not Send because a non-Send local is live across .await` (`note: field \`wheel\` is not \`Send\``) (`rc=1`).
     - `run --interp`: silently accepted (`rc=0`, mode divergence).
3. **F7 (user raw-pointer struct across `.await` & mode divergence)**:
   - `struct RawHold { p: *mut u8 }` held across `.await` and spawned on `Executor`:
     - `check` & `build`: `error[AX_ASYNC_FUTURE_NOT_SEND]` (`note: field \`p\` is not \`Send\``) (`rc=1`).
     - `run --interp`: silently accepted (`rc=0`, mode divergence).
4. **Generic `+ Send` wrapper hiding non-`Send` coroutine**:
   - `fn spawn_all<F: Future<Output = i64> + Send>(exec: view<Executor>, fut: F)` called with `hold_ptr()` silently passed (`rc=0`) in all three modes (`check`, `run --interp`, `build`) because `check_all_bounds` ran before async state-machine lowering populated `TY_COROUTINE.fields`, and `pipe_check_spawn_send` only checked calls named `"spawn"`.
5. **False `"explicit negative impl"` note (Rule 2)**:
   - In `compiler/traits/solver.ax` (`find_auto_trait_failure_reason`), `TY_COROUTINE` recursed into every field without checking `!type_satisfies_auto_trait(...)` first, and `TY_STRUCT` fell through to `return 1u8` (`NOTE_NEG_IMPL`: `"explicit negative impl for \`X\` is not \`Send\`"`) even when no negative impl existed — falsely blaming `Send` structs like `SocketAddr` whenever another field in the coroutine was `!Send`.

## Root Causes & Fixes (Rules 1–4 + Harness)
- **Rule 1 (`compiler/types/typeck.ax`, `compiler/traits/solver.ax`)**:
  - `verify_closures_and_spawns` in `compiler/types/typeck.ax` now skips shallow top-level `HIR_ITEM_FN` clones of `impl` methods via `find_orig_impl_member_with_thir` (matching Pass 2), so generic `impl` methods like `TaskGroup<T>.spawn<F: Future<Output = T> + Send>` are checked once with `caller_impl` properly set and `param_index` aligned (`impl_n + fn_idx`).
  - `compiler/traits/solver.ax` adds `solver_where_proj_target_sv` / `solver_item_assoc_target_sv` / `solver_bound_list_assoc_target_sv` so `where F.Output: Send` (associated type projections bound by `F: Future<Output = T>`) is honored in both `item_declares_param_bound` and `check_item_bounds`.
- **Rule 2 (`compiler/traits/solver.ax`)**:
  - `find_auto_trait_failure_reason` now checks `!type_satisfies_auto_trait(...)` before recursing into `TY_COROUTINE` `ret_type`, `fields`, and `args`.
  - `TY_STRUCT` no longer falls back to `return 1u8` (`NOTE_NEG_IMPL`): explicit negative impls are reported only when an `is_negative` impl actually matches; if all fields are `Send` (conditional positive impl bound failure), it inspects generic `args` or returns `0u8`. `TY_ENUM` similarly returns `0u8` when no variant payload failed. Arrays/tuples of `Send` remain `Send`.
- **Rule 3 (`compiler/driver/pipeline.ax`)**:
  - Unified post-async-lowering `Send`/`Share` verification in `pipe_check_spawn_send`, invoked after async lowering in both `pipeline_stage_own` (`check`, `build`) and `pipeline_stage_interp` (`run --interp`).
  - Extended `pipe_scan_spawn_expr` to walk all HIR expression kinds, skip top-level `impl` method clones (`pipe_is_impl_fn_clone`), and re-check non-spawn generic instantiations in `ctx.thir.expr_substs` whose type args contain a lowered `TY_COROUTINE` (catching `spawn_all(view(exec), hold_ptr())` while deduplicating free `"spawn"` `HIR_EXPR_PATH` entries in `pipe_expr_is_spawn`).
- **Rule 4 (`std/async/timer.ax`)**:
  - Added `unsafe impl Send for SleepFuture {}` with safety comment documenting that `TimerWheel` is internally locked by `TimerWheel.lock` and outlives every registered timer.
- **E11.6 Direct Form & Harness Support (`.claude/skills/axiom-tasks/scripts/{bundles.py,taskctl.py,selftest.py}`, `tests/conformance/p11/e11_6_async_io/`)**:
  - Converted `tests/conformance/p11/e11_6_async_io/taskgroup_async_io.ax` to a plain live-std run test from `src/taskgroup_async_io.axsrc` (preserving exact `// stdout:`) and deleted `gen_tests.py`, `src/taskgroup_async_io.axsrc`, and `check_conformance_bundles.test`.
  - Removed `tests/conformance/p11/e11_6_async_io/gen_tests.py` from `EXTRA_GENERATORS` in `bundles.py`, added `keep=()` to `bundles.regen` and `taskctl.py` (`snapshot` and `bundles_for_commit`) so in-place unbundled files are preserved while dropped from `tests/selfhost/generated-files.txt`, and added regression tests in `selftest.py`.

## Build, Fixed-Point & Verification (`build-snap-T428d/`, HEAD `7a757b8`, `-j 2`)
- **Harness selftest**: `python .claude/skills/axiom-tasks/scripts/selftest.py` -> `161/161 checks passed`.
- **Snapshot refresh**: `python .claude/skills/axiom-tasks/scripts/taskctl.py snapshot T428d` -> `HEAD 7a757b8 + 16 changed, 3 deleted file(s) of T428d`; `47 generator(s), 164 file(s)` regenerated; `taskgroup_async_io.ax` preserved and dropped from manifest.
- **Stage 1 -> Stage 2 -> Stage 3 Fixed-Point (`python tools/build_axiomc.py --out build --root . --stage 2`)**:
  - `STAGE1 OK`: `axiomc1.exe` (`35,140,096` bytes, `sha256=28a55a7633997778`)
  - `FIXED-POINT (O1) OK`: `sha256(axiomc2_O1) == sha256(axiomc3_O1) == 9246997093507c30ddbdc2dd2ff2ea3e552abd87881d0921b51aa416c4f02d79` (`9,409,536` bytes)
  - `STAGE0-GUARD OK`: byte-identical `.exe` on 6 smoke programs
- **Targeted tests (`--no-cache -j 2 --verbose`)**:
  - `ui/async/send_generic_bound` (5/5), `run/async/send_futures_executor` (6/6 across `interp`/`native`/`native-O1`), `conformance/p11/e11_6_async_io/taskgroup_async_io` (3/3), `ui/async/send_bounds` (3/3), `conformance/p11/e11_4_async/async_ui_send_bounds` (1/1): **`TOTAL 18 PASS 18 FAIL 0 SKIP 0 XFAIL 0`**, `WEAK-NATIVE 0`.
- **Cross-mode JSON diagnostic parity (`check` vs `run --interp` vs `build`)**:
  - All 5 `tests/ui/async/send_generic_bound/*.ax` cases verified identical exit codes and JSON diagnostics `(severity, code, file, line, col, message, notes)` across `check`, `run --interp`, and `build` (`ALL MODE PARITY CHECKS OK`).
- **Required suites (`--filter ui --filter typeck --filter std/async --filter conformance/p11 --filter run/async --filter selfhost/typeck --filter selfhost/traits --filter bundles_current -j 2`)**:
  - **`TOTAL 1244 PASS 1241 FAIL 0 SKIP 3 XFAIL 0`**, `WEAK-NATIVE 0`.
- **`taskgate.py` (`_workspaces/artifacts/taskgate-T428d.json`)**:
  - `TOTAL 1217 PASS 1215 FAIL 1 SKIP 1 XFAIL 0`, `WEAK-NATIVE 0` in own/changed tests, `archcheck: clean (252 files scanned, 0 violations)`, `smoke-check: OK`.
  - Sole failure is pre-existing on HEAD `7a757b8`: `selfhost/stage1/stage1_bootstrap.test` (`check --json` mismatch between frozen C `axiom0` [5 errors] and self-hosted `axiomc2` [6 errors matching `ui_tests.ax`'s 6 `//~ ERROR` annotations] on `tests/ui/resolve/ui_tests.ax`, also observed on unmodified HEAD in T428o). Zero T428d regressions.
- **Main repo hygiene**:
  - `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T428d`: 0 `REFUSED`.
  - `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`.

## Files changed
- .claude/skills/axiom-tasks/scripts/bundles.py
- .claude/skills/axiom-tasks/scripts/selftest.py
- .claude/skills/axiom-tasks/scripts/taskctl.py
- compiler/driver/pipeline.ax
- compiler/traits/solver.ax
- compiler/types/typeck.ax
- std/async/timer.ax
- tests/conformance/p11/e11_6_async_io/check_conformance_bundles.test
- tests/conformance/p11/e11_6_async_io/gen_tests.py
- tests/conformance/p11/e11_6_async_io/src/taskgroup_async_io.axsrc
- tests/conformance/p11/e11_6_async_io/taskgroup_async_io.ax
- tests/run/async/send_futures_executor/socket_addr_and_sleep_on_executor.ax
- tests/run/async/send_futures_executor/taskgroup_live_std_spawn.ax
- tests/ui/async/send_generic_bound/future_raw_ptr_not_send_err.ax
- tests/ui/async/send_generic_bound/future_raw_ptr_via_generic_err.ax
- tests/ui/async/send_generic_bound/future_socket_addr_and_sleep_ok.ax
- tests/ui/async/send_generic_bound/generic_spawn_missing_send_err.ax
- tests/ui/async/send_generic_bound/generic_spawn_with_send_ok.ax

## Status
STATUS: COMPLETE round=0
