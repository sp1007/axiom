# T536 report

## Summary
Implementation of task-boundary panic capture in `std/async` is written and works natively (`--panic unwind`, native-O0 and
native-O1, exact stdout + exit code). The task is **BLOCKED** because the MIR interpreter (the oracle) cannot run
`std.panic.catch_unwind` in any program that contains a `@lang("host_intrinsic")` function, which every `std.asyn` program
does. Since `tcb_poll_fn` now polls every task through `catch_unwind`, landing this change would turn the interp leg of every
task-spawning async test (tests/std/async, tests/conformance/p11/e11_5_executors, ...) into `panic: unresolved function call`
or a hang, in every panic mode. This is the root of T577 (todo), and it is broader than T577's `Box` description.

Design (std side, ready to land once the interpreter is fixed):
- `tcb_poll_fn<F, T>` (`std/async/task.ax`) stores the task and context pointers in two `@thread_local` cells and calls
  `catch_unwind<Poll<T>>(tcb_poll_trampoline<F, T>)`; the trampoline (capture-less `fn() -> Poll<T>`, because `catch_unwind`
  takes no closure) reads both cells before polling, so a nested poll on the same thread cannot confuse it. On `Err(e)`: the
  payload is stored in the control block (`TaskSlot.has_panic` / `TaskSlot.panic_error`), the future is dropped, the task is
  published `TASK_PANICKED` and the joiner is woken (`task_finish`). The worker thread returns normally to its run loop.
- Payload access: `task_panic_error(raw)` (re-exported from `std.asyn`), `TaskHandle.panic_error()`,
  `LocalTaskHandle.panic_error()` (Some once the task ended as `Panicked` through a caught panic), and
  `TaskGroup.failure_panic()` (payload of the first panicked child, recorded with `failure_index` in `poll_failure` /
  `try_next`). Both spawn paths (`spawn`, `spawn_local` in `executor.ax`) initialise `has_panic = false`.
- There is no separate `group_poll_fn`: `TaskGroup.spawn` goes through `Executor.spawn`, so `tcb_poll_fn` is the only task
  boundary and the group sees the result through the child's task state.
- `--panic abort` (the default): `catch_unwind` calls its argument directly, so a panic still aborts at the site (exit 101,
  no destructor). Tested on `LocalExecutor` (`abort_mode_task_panic_exits.ax`).

Decisions (for the architect):
1. `task_panic(cx)` is **kept** as an explicit, documented API (cooperative failure report without a panic; works under
   `--panic abort`; ends the task as `Panicked` with no payload). Reason: ~45 existing tests and bundles outside this task's
   paths use it, and it is still the only containment under `--panic abort`.
2. `TaskResult.Panicked` / `TaskError.Panicked` keep their payload-less shape (SPEC-34 AXS-EXEC-007 writes
   `Panicked(TaskPanic)`). Changing the variants would break every `match` on them in the ~50 test files and bundles outside
   this task's paths. The payload is exposed through `panic_error()` / `failure_panic()` instead. Spec deviation, recorded below.
3. Tests read panic messages only from built-in panics (`division by zero`, `arithmetic overflow`) so they do not depend on
   T576 (user `panic("..")` text).

## Files changed
(The `_workspaces/parked/T536-wip/` entries are deletions.)
- std/async/task.ax
- std/async/executor.ax
- std/async/group.ax
- std/async/mod.ax
- tests/std/async/panic_capture/local_panic_unwind_drop_order.ax
- tests/std/async/panic_capture/group_child_panic_unwind.ax
- tests/std/async/panic_capture/abort_mode_task_panic_exits.ax
- _workspaces/parked/T536-wip/BASE
- _workspaces/parked/T536-wip/std-async.diff
- _workspaces/parked/T536-wip/std/async/executor.ax
- _workspaces/parked/T536-wip/std/async/group.ax
- _workspaces/parked/T536-wip/std/async/mod.ax
- _workspaces/parked/T536-wip/std/async/task.ax
- _workspaces/parked/T536-wip/tests/std/async/panic_capture/abort_mode_task_panic_exits.ax
- _workspaces/parked/T536-wip/tests/std/async/panic_capture/group_child_panic_unwind.ax
- _workspaces/parked/T536-wip/tests/std/async/panic_capture/local_panic_unwind_drop_order.ax

## Tests
All in snapshot `build-snap-T536` (HEAD 5e9538e3 + the files above copied in). `python tools/build_axiomc.py --out build`:
`FIXED-POINT (O1) OK` (sha256 axiomc2_O1 == axiomc3_O1 == 1542df6b...), `STAGE0-GUARD OK`.
- `tests/std/async/panic_capture` (`axtest.py --compiler build/axiomc1.exe -j 2 --no-cache`): every **native** and
  **native-O1** leg passes with exact stdout and exit code (`local_panic_unwind_drop_order`, `group_child_panic_unwind` run
  3x in a row with identical output, `abort_mode_task_panic_exits` exit 101 + exact stderr). Every **interp** leg fails:
  `panic: unresolved function call` (exit 101) or a timeout for the multi-threaded executor (worker thread dies on the
  interpreter error, the joiner waits forever). WEAK-NATIVE 0.
- Existing async suites with the change, `axtest.py --compiler build/axiomc1.exe --filter std/async/ -j 2 --no-cache`:
  `TOTAL 199 PASS 156 FAIL 43`, `WEAK-NATIVE 0`. **All 43 failures are `[interp]` legs** (25 `panic: unresolved function
  call`, 18 timeouts of multi-threaded executors whose worker died on that error), spread over executor, executor_reactor_mt,
  io, reactor, structured, waker, waker_qa and panic_capture. Every `[native]` and `[native-O1]` leg passes, including
  `structured/task_panic_contained` (cooperative `task_panic`) and the regenerated bundles. These interp legs pass on HEAD, so
  this is the regression that blocks landing.
- Without the change (HEAD `std/async`), the probe program `d.ax` (one `spawn_local` + `run` + `join_blocking`) exits 11 in the
  interpreter; with it, `panic: unresolved function call`. Replacing only the `catch_unwind<Poll<T>>(..)` call by a direct
  call of the trampoline makes it pass again, so the regression is exactly the `catch_unwind` call.
- `tools/taskgate.py --task T536` was not run: the task is blocked and the interp legs are known to fail.

## Spec deviations
- SPEC-34 AXS-EXEC-007 item 2: `TaskResult.Panicked(TaskPanic)` / `TaskError.Panicked(TaskPanic)` are not carried as variant
  payloads (Decision 2); the payload is reachable through `panic_error()` / `failure_panic()`.

## Follow-ups
1. **BLOCKER — interpreter: `catch_unwind` fails whenever a `@lang("host_intrinsic")` function is in the program**
   (`compiler/interp`, owner axiom-semantics; this is the real root of T577, whose `Box` repro pulls in `std.core.host`).
   Minimal repro (interp exit 101 `panic: unresolved function call`; native exit 3; without the `use std.core.host.thread_yield`
   line the interpreter also exits 3):
   ```
   use std.panic.catch_unwind
   use std.core.result.Result
   use std.core.host.thread_yield

   fn probe() -> u32 { 3u32 }

   fn main() -> i32 {
       match catch_unwind<u32>(probe) { Result.Ok(v) => v as i32, Result.Err(_) => 100 }
   }
   ```
   Bisected: a module with a single `@lang("host_intrinsic") pub fn thread_yield() {}` triggers it; one with an `@intrinsic`
   host function (`read`) or a plain function does not. Generic arguments, module of the caller, fn-pointer reachability and
   `--panic` mode are irrelevant (all tried). The failing path is `interp_try_eval_panic_intrinsic` /
   `find_func_by_symbol` -> `eval_call_into` in `compiler/interp/interp.ax` (not further diagnosed: outside this task's paths).
   T536 should be unblocked by T577 with this repro added to its scope, then rerun unchanged.
2. **Native: an `async fn` task that panics after an `.await` drops none of its state-resident locals** (`--panic unwind`). The
   callee frame's locals are dropped (`drop inner`), but neither a local created after the `.await` nor one live across it is
   dropped, neither by the unwind of the generated `poll` nor by dropping the future afterwards (SPEC-34 AXS-EXEC-007 item 2:
   "drops initialized task-local resources", `STATE_PANICKED`). Repro (expected stdout `... drop inner\ndrop after-await\ndrop
   across-await\nsurvivor done\n...`, actual `... drop inner\nsurvivor done\n...`, native-O0 and -O1):
   ```
   pub async fn worker(start: i32) -> i64 {
       let held = Noisy { name: "across-await" };
       yield_now().await;
       let later = Noisy { name: "after-await" };
       let _ = later.name;
       let _ = held.name;
       let one: i32 = 1i32;
       (start + one) as i64      // start = i32 max: overflow panic
   }
   ```
   (spawned with `LocalExecutor.spawn_local(worker(2147483647i32))`, `Noisy` prints in `drop`.) Owner: async lowering
   (`compiler/mir` async state machine cleanup under unwind). The test was left out of this task's directory for lack of a fix
   task; it should be added (`tests/std/async/panic_capture/async_fn_panic_after_await.ax`) by that task.
3. **`--panic abort` (default): a panic on an `Executor` worker thread does not terminate the process.** It prints
   `panic: division by zero` and the worker thread ends, but the process keeps running and the joiner waits forever (exit by
   timeout). SPEC-34 AXS-EXEC-007 item 1 requires exit 101. The per-thread containment lives in the thread runtime / host
   layer (not in `std/async`). Repro: `Executor.new(2)`, `exec.spawn(f)` where `f.poll` divides by a zero field,
   `h.join_blocking()` -> hangs (native and interp). Owner: whoever owns `std/thread` + the runtime abort path.
4. When Follow-up 1 is fixed, re-run `tests/std/async/**`, `tests/conformance/p11/e11_5_executors`, `tests/perf/p11_executor`
   in all modes: the native legs were already checked here (see Tests), the interp legs are the ones that change.

## Round 0 (re-run after unblock, 2026-12-19)
The blocker (Follow-up 1, interpreter `catch_unwind` with a `@lang("host_intrinsic")` fn) was fixed by T577. `std/async` has
not moved since the parked BASE 5e9538e3, so the parked WIP was copied back unchanged (the resulting `git diff std/async` is
byte-identical to the parked `std-async.diff`). The parked directory `_workspaces/parked/T536-wip/` is deleted in this
change set (listed above).

Tests, in snapshot `build-snap-T536` (HEAD f4952286 + this change set):
- `python tools/build_axiomc.py --out build`: STAGE1 OK, `FIXED-POINT (O1) OK` (sha256 2cab7a36...), `STAGE0-GUARD OK`,
  `BUILD-AXIOMC OK`.
- `axtest.py --compiler build/axiomc1.exe -j 1 --no-cache --filter std/async/panic_capture`: TOTAL 9 PASS 9 (interp,
  native, native-O1 for each of the 3 tests; exact stdout + exit code), WEAK-NATIVE 0.
- `axtest.py --compiler build/axiomc.exe -j 2 --no-cache --filter std/async/ --filter conformance/p11/e11_5_executors
  --filter perf/p11_executor`: TOTAL 246 PASS 246 FAIL 0, WEAK-NATIVE 0. Every interp leg that failed in the
  first attempt (43) now passes.
- Every other test directory that imports `std.asyn` (conformance/p11/e11_6_async_io, run/async/**, std/net/
  oracle_listener_backlog, perf/p11_executor_interp_tick, modules/std_fs_import, modules/std_on_demand, run/
  layout_fwd_pointee, ui/async/send_generic_bound, ui/comptime, ui/concurrency/spawn_contract, ui/freestanding), with
  `build/axiomc.exe -j 2 --no-cache`: TOTAL 428 PASS 427 FAIL 1. The single failure is `ui/comptime/static_err.ax`. That
  test is `requires: axiom0-internal` (the C compiler's AX_TYPE_UNSUPPORTED_IN_BOOTSTRAP), so axiomc fails it whatever
  `std/async` contains. It came in only because the directory filter was broad, and it is unrelated to this change.
- `tools/taskgate.py` was not run here; the per-task gate is QA's.

Follow-ups 2 and 3 above are already filed as T536a / T536b (ADR-0063 §3). The tests here avoid both cases.
Decisions 1 and 2 were confirmed by ADR-0063 §1/§2.

STATUS: COMPLETE round=0
