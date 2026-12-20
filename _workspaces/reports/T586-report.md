# T586 report
## Summary
Under `--panic unwind` a panic that escapes a spawned OS thread now ends only that thread (SPEC-54 AXS-PAN-004 item 3,
REQ-CONC-037 / REQ-CONC-081): the unwinder runs the thread's `Drop`s inner to outer, the thread ends, the joiner sees the
failure, the parent and other threads keep running. A panic that reaches `main` still exits 101 with `panic: <msg>`.

### Root cause
Under `--panic unwind` a panic is `__ax_unwind_raise` -> `RaiseException`; it never reaches `axiom_panic` and therefore
never the T538 panic hook (`win_thread_panic_hook` -> `win_thread_panic_contain`). The only catch scope for an uncaught
panic is `__ax_main_guard`, which wraps `main` on the main thread. On a `CreateThread` thread the SEH search found no
handler after the cleanup pads ran, so the OS's unhandled-exception path terminated the whole process (status 127 in the
harness), before `join` returned.

### Option chosen: std-level `catch_unwind` at the thread roots (not a linker-level `__ax_thread_guard`)
- `std/sys/windows/thread.ax` `win_thread_trampoline`: for every contained thread the entry runs inside
  `std.panic.catch_unwind<i64>(win_thread_run_entry)` (`win_thread_run_entry` finds the calling thread's slot by
  `win_tid` under the runtime lock and calls `entry(ctx)`; no TLS hand-off needed). On `Err` the slot is marked exactly
  as `win_thread_panic_contain` does: `panicked = 1`, `ret_val = -101`, DONE bit in a std.thread packet (`TKPR` magic),
  then the normal finish path (`finished`, `win_tid = 0`, detached cleanup) and a normal return from the trampoline.
  Threads spawned `uncontained` (Executor workers, T536b `EXEC_WORKER_CTX_MAGIC`) call their entry directly as before
  in both modes, so the T536/T536b worker policy is untouched.
- `std/thread/mod.ax` `ax_spawn_trampoline` (used by `spawn`, `Builder.spawn`, `Scope.spawn`): the closure runs inside
  `catch_unwind<T>(ax_spawn_run_closure<F, T>)` (closure pointer handed off through the `@thread_local`
  `SPAWN_RUN_CLOSURE`, the same pattern as `tcb_poll_trampoline` in std/async/task.ax). On `Err(e)` the thread stores
  `Err(ThreadPanic { message: <owned copy of e.message>, thread_id })` as its result and returns status 101. `join`
  (both handle kinds) now runs the phase-3 "contained by the hook" path only when no result was stored
  (`rc != 0 || val_ptr == 0`), so the stored `Err` with the real message is returned; the scope drain still sees the
  nonzero status and raises "unjoined scoped thread panicked" for an unjoined panicked scoped thread.
- Why not a linker guard: `catch_unwind` already lowers to the landing-pad/payload machinery (T523/T585), is a plain call
  under `--panic abort` (abort images are unchanged: no `__ax_unwind_*` relocation, so no unwind runtime is emitted —
  verified with `objdump -t` on an abort-mode `--emit=obj`), works identically in the interpreter (so
  `ThreadPanic.message()` is the real message in interp and native), needs no new blob code, no new `.pdata`/`.xdata`,
  no change to the `--rt-obj` writer, and no host-intrinsic routing through `std/core/host.ax` (the lock was not used).
  `compiler/link/import.ax` is unchanged.
- Under `--panic abort` nothing changes: `catch_unwind` is a direct call, the T538 hook path contains the panic and
  `join` returns `Err("child thread panicked")` as before (checked by hand and by `std/thread/native_panic_hook`).

### Interpreter observation (expectation of the repro)
The task text expected `rc nonzero` for the raw `thread_join`. The interpreter prints `rc zero`: `thread_join` returns 0
(the thread was joined) and the failure is reported through the out value `-101`, which is also the native abort-mode
contract (`__ax_host_thread_join` returns 0 and `*out_ret = ret_val`). I consider the interpreter right (it agrees with
the T538 slot protocol and the host contract: rc is the status of the join call, out_ret the thread's status), so
`host_thread_uncaught_diff.ax` expects `rc zero` and additionally prints `ret -101` (the observable failure).

## Files changed
- std/sys/windows/thread.ax
- std/thread/mod.ax
- tests/run/thread_panic_unwind/host_thread_uncaught_diff.ax
- tests/run/thread_panic_unwind/std_thread_join_err_message.ax
- tests/run/thread_panic_unwind/two_threads_one_panics.ax
- tests/run/thread_panic_unwind/detached_thread_panics.ax
- tests/run/thread_panic_unwind/thread_panics_inside_catch_unwind.ax
- tests/run/thread_panic_unwind/main_uncaught_still_exits_101.ax
- tests/run/thread_panic_unwind/scoped_join_err_message.ax
- tests/run/thread_panic_unwind/unjoined_scoped_panic_reaches_main.ax
- _workspaces/reports/T586-report.md

## Tests
New directory `tests/run/thread_panic_unwind/` (`// flags: --panic unwind`, exact `// stdout:` and `// exit:`, no
`xfail`; run tests execute interp / native / native-O1, the diff test interp / native-O0 / native-O1):
- `host_thread_uncaught_diff.ax` (`test: diff`): the T577 QA repro; `drop leaf\ndrop entry\njoined\nrc zero\nret -101\ndrop main\n`, exit 0.
- `std_thread_join_err_message.ax`: `join()` is `Err`, `message()` = `boom`; with a guard: `drop guard` before join returns, message `guarded`.
- `two_threads_one_panics.ax`: `b` returns 42 through `join`, `a` panics (`a-failed`).
- `detached_thread_panics.ax`: detached thread panics, main observes the unwind through an atomic, spawns/joins another thread, exits 0.
- `thread_panics_inside_catch_unwind.ax`: caught inside the thread -> `join()` is `Ok(9)`.
- `main_uncaught_still_exits_101.ax`: after a contained thread panic, a panic in `main` runs main's guard, exits 101, stderr `panic: main-boom`.
- `scoped_join_err_message.ax`: `Scope.spawn` thread panics, `ScopedJoinHandle.join()` is `Err("s-boom")`, sibling returns 3, scope returns.
- `unjoined_scoped_panic_reaches_main.ax`: unjoined panicked scoped thread -> "unjoined scoped thread panicked" on main, exit 101.

Pre-fix evidence (HEAD compiler with HEAD std): `host_thread_uncaught_diff` native prints `drop leaf\ndrop entry` and
exits 127; `std_thread_join_err_message` exits 127; `unjoined_scoped_panic_reaches_main` prints `drop scoped`, exits 127.
The interpreter already gave the expected output for the raw repro.

Results:
- Cached HEAD stage-2 compiler (`axiomc2_O1_09b93a7375e493ab.exe`, compiler sources identical, std from the snapshot):
  `axtest.py --no-cache -j 2 run/thread_panic_unwind`: TOTAL 22 PASS 22, WEAK-NATIVE 0.
- Same compiler, `--no-cache -j 2 std/thread run/concurrency std/async std/sync conformance/p13/e13_5_panic_unwinding
  run/catch_unwind run/catch_unwind_box run/catch_unwind_host_intrinsic run/catch_unwind_threads run/panic_hook_slot
  run/panic_native run/panic_message run/panic_oracle conformance/p11/e11_5_executors`: TOTAL 749 PASS 749 FAIL 0,
  WEAK-NATIVE 0 (includes the T538 abort-mode containment tests `std/thread/native_panic_hook` and the T536b
  `abort_worker_panic` tests).
- Snapshot `build-snap-T586` (HEAD 141977a + this change set), `python tools/build_axiomc.py --out build`:
  `STAGE1 OK`, `SEED-A (O1) OK`, `STAGE2 (O1) OK`, `STAGE3 (O1) OK`, `FIXED-POINT (O1) OK` (sha256 ceaa64564fc6...),
  `STAGE0-GUARD OK`, `BUILD-AXIOMC OK` (the compiler links std/sys/windows/thread.ax, built in abort mode).
- Stage-2 compiler `build/axiomc2.exe`, `--no-cache -j 2 run/thread_panic_unwind std/thread run/catch_unwind_threads
  conformance/p13/e13_5_panic_unwinding`: TOTAL 132 PASS 132 FAIL 0, WEAK-NATIVE 0.
- `--smoke -j 2`: TOTAL 59 PASS 59 FAIL 0, WEAK-NATIVE 0.
- `--no-cache -j 2 link/dll/gnu_ld_run` (GNU `ld` cross-link of every native `test: run` under tests/run, including the
  seven new run tests, self-linked vs GNU-linked output compared): TOTAL 1 PASS 1.
- Abort mode unchanged: `std_thread_join_err_message.ax` built without `--panic unwind` prints `panic: boom` /
  `err child thread panicked` (T538 hook path) and its `--emit=obj` has no `__ax_unwind_*` symbol.

## Spec deviations
none

## Follow-ups
- GNU `ld` cross-link oracle (`tests/link/dll/gnu_ld_run_oracle.py`) compiles the host-provider objects
  (`thread.ax` + `fiber.ax`) without `--panic unwind`, so in a GNU-ld-linked unwind program a *raw* `thread_spawn`
  thread has no root guard (std.thread threads are covered: their guard is in `std.thread`, compiled into the program
  object). The oracle only runs `test: run` files; the raw-thread test here is `test: diff`, so nothing fails, but a
  per-mode provider build (or compiling the providers with the test's `--panic` flag) would close the gap. Not in this
  task's paths.
- A thread whose panic is contained under `--panic unwind` prints nothing on stderr (the abort path prints
  `panic: <msg>` before the hook). Printing would need `__ax_unwind_report` from Axiom code without creating an
  `__ax_unwind_*` relocation in abort images; left as is (stdout/exit semantics match the interpreter).

STATUS: COMPLETE round=0
