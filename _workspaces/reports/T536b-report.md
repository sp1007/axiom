# T536b report

## Summary
Under `--panic abort` a panic on a worker thread of the multi-threaded `Executor` now ends the whole process with exit
code 101 after `panic: <msg>` (SPEC-34 AXS-EXEC-007 item 1, REQ-ASY-051, ADR-0063 §3). This holds in the interpreter
and in native O0 and O1. Before the fix, the worker thread was contained like a user thread (T538) and the joiner
waited forever. The baseline run of the new tests on HEAD timed out in every leg.

Mechanism (engineer's choice, per-slot flag set at spawn): **spawn-context tag**.
- `std/async/executor.ax`: `WorkerData` (`@repr(C)`, the `ctx` passed to `host.thread_spawn`) now starts with
  `magic: u64 = EXEC_WORKER_MAGIC` (0x4158455857524B52, "AXEXWRKR"), set in `Executor.new` before the workers are spawned.
  This follows the existing `AXTHRPKT` convention: both thread runtimes already read the u64 at offset 0 of the spawn
  context of `std.thread` packets.
- `std/sys/windows/thread.ax` (native): `WinThreadSlot.pad0` becomes `uncontained: u32`, so the layout is unchanged.
  `__ax_host_thread_spawn` sets it when the context starts with `EXEC_WORKER_CTX_MAGIC`. When it is set,
  `win_thread_panic_contain` leaves the critical section and returns, so the hook returns and `axiom_panic` exits 101.
  The module comment documents this. The fiber hook still delegates to `win_thread_panic_contain`, so it gets the same
  behaviour.
- `compiler/interp/interp.ax` (interpreter): `sched_thread_panic_death` already reads the spawn-context magic for
  `AXTHRPKT`. On `EXEC_WORKER_MAGIC` it restores the pending panic state and returns, as it does for the main thread.
  The scheduler loop (`while !ctx.failed`) then stops and the run ends with 101.
- Under `--panic unwind`, `catch_unwind` in `tcb_poll_fn` (T536) catches the panic first, so the outcome there is
  unchanged (`worker_panic_unwind_joins.ax`).
- User `std.thread.spawn` threads keep T538 containment, including while an `Executor` runs
  (`user_thread_still_contained.ax`).

Why not a new spawn variant or intrinsic: portable std can reach the thread runtime only through `host.thread_spawn`.
A new host intrinsic would need compiler intrinsic tables plus both runtimes. The tag needs no new API and reuses a
convention both runtimes already have.

### interp.ax and the T557 work in progress (accept needs care)
`compiler/interp/interp.ax` in the main tree also holds orphaned, uncommitted T557 edits: two hunks, the `use
compiler.interp.exec.reflect.*` lines and the reflect call in `eval_call_into`. They depend on the untracked
`compiler/interp/exec/`. T557 is back in todo (requeued 2026-12-17). T536b's change to that file is **two hunks inside
`sched_thread_panic_death`** (about line 9750) and does not touch the T557 lines.
- The exact T536b hunks are in `_workspaces/T536b-interp.patch`. It applies to HEAD: `git apply --check --cached`
  passes.
- I moved `compiler/interp/interp.ax` from `locks:` to `paths:` in the task file. The snapshot gate copies the whole
  main-tree file, which would bring in the T557 hunks and fail the build (`compiler/interp/exec/` is missing). In
  `build-snap-T536b` I therefore replaced the file with `git show HEAD:compiler/interp/interp.ax` plus that patch, and
  all results below come from that state. QA and accept must do the same. One way: move T557's two hunks aside
  (`git diff compiler/interp/interp.ax` minus the T536b patch), then accept, then restore them. Another way: stage only
  `_workspaces/T536b-interp.patch` with `git apply --cached`. Staging the whole file would commit T557's broken WIP.

## Files changed
- std/sys/windows/thread.ax
- std/async/executor.ax
- compiler/interp/interp.ax
- tests/std/async/abort_worker_panic/worker_panic_exits_101.ax
- tests/std/async/abort_worker_panic/worker_panic_other_task_in_flight.ax
- tests/std/async/abort_worker_panic/group_child_panic_abort.ax
- tests/std/async/abort_worker_panic/worker_panic_unwind_joins.ax
- tests/std/async/abort_worker_panic/user_thread_still_contained.ax
- tests/ui/comptime/qa_t575_handle_names_err.ax
- tests/ui/comptime/qa_t575_std_audit_err.ax

(The task file front-matter was also edited to move `compiler/interp/interp.ax` from `locks:` to `paths:`. The helper
patch `_workspaces/T536b-interp.patch` and the logs `_workspaces/T536b_*.log` are working files only and are not
meant to be committed.)

## Tests
All tests were run in `build-snap-T536b` (HEAD 7f1cb2e + T536b changes, interp.ax = HEAD + T536b patch). The build is
`python tools/build_axiomc.py --out build`: BUILD-AXIOMC OK, fixed point O1 OK, STAGE0-GUARD OK
(axiomc sha256 0171e6b0…).
- New tests `tests/std/async/abort_worker_panic/` (5 files × interp/native/native-O1): **15/15 PASS**,
  WEAK-NATIVE 0. All abort tests check exact stdout, `exit: 101` and exact stderr `panic: <msg>\n`, with a timeout
  of 60 s.
  - `worker_panic_exits_101`: the task's repro (`Executor.new(2)`, a poll divides by a zero field, `join_blocking`).
  - `worker_panic_other_task_in_flight`: the panic happens while a 1,000,000-poll sibling task is mid-flight on the
    other worker.
  - `group_child_panic_abort`: an i32 overflow inside a `TaskGroup` child on `Executor`.
  - `worker_panic_unwind_joins`: the `--panic unwind` counterpart. The joiner sees `Panicked` with the payload message,
    the drops run, the worker survives and the process exits 0.
  - `user_thread_still_contained`: with an `Executor` alive, a `std.thread.spawn` panic is still contained and `join`
    returns `Err`.
- Mutation / before-fix proof: the same tests on the unmodified HEAD std and compiler
  (`_workspaces/artifacts/compiler-cache/axiomc2_O1_0bc1176874b5f3bb.exe`). The three abort repros TIMEOUT in
  interp, native and native-O1. With the std fix but the HEAD interpreter, the native legs PASS and the interp legs
  still TIMEOUT. This shows each half of the fix is checked by its own legs.
- Acceptance suites: `axtest -j 2 std/async/ std/thread/ run/panic_hook_slot conformance/p11/e11_5_executors
  conformance/p11/e11_3_threads_sync perf/p11_executor` → **TOTAL 370 PASS 370 FAIL 0**, WEAK-NATIVE 0.
- Interpreter-affected extra: `axtest -j 2 run/thread run/panic run/catch_unwind run/unwind run/fiber` →
  **TOTAL 274 PASS 274 FAIL 0**, WEAK-NATIVE 0.

## Spec deviations
none

## Follow-ups
1. The interpreter does not print `panic: <msg>` on stderr for a **contained** user-thread panic under `--panic abort`,
   but native does (T538 hook path). This was observed in `user_thread_still_contained` and predates T536b; the test
   does not compare stderr for that reason. Proposed fix for the interpreter owner (axiom-semantics): report the
   contained thread's panic message in `sched_thread_panic_death` the same way native does.
2. Board hygiene: T557's orphaned WIP in the main-tree `compiler/interp/interp.ax` and the untracked
   `compiler/interp/exec/` should be parked, for example under `_workspaces/parked/T557-wip/`. Until then any task
   that edits interp.ax hits the same staging problem.

## Round 1
QA finding (`_workspaces/reports/T536b-qa.md`): two comptime UI tests build `WorkerData { ... }` literals. After the
new first field `magic` was added, they failed with AX_TYPE_MISSING_FIELD before reaching the expected
AX_CTM_RESOURCE_ESCAPE.
- Fix: added `magic: 0u64,` as the first field of the literal in `tests/ui/comptime/qa_t575_handle_names_err.ax` and
  in `tests/ui/comptime/qa_t575_std_audit_err.ax`. Both files were added to the task's `paths:` and to `## Files changed`.
- Repo-wide search for `WorkerData {` literals in tests/ (outside selfhost), std/, compiler/ and examples/ found no
  others. The `current_worker(...) -> *mut WorkerData` hits are bundled std copies with their own struct definitions
  and are unaffected.
- The QA-added `tests/std/async/abort_worker_panic/qa_*.ax` files are kept unchanged.
- interp.ax status: the main-tree `git diff compiler/interp/interp.ax` now contains only the two T536b hunks (15 lines).
  The orphaned T557 hunks described above are no longer present, so whole-file staging is now safe.
  `_workspaces/T536b-interp.patch` still matches.
- Re-test in a refreshed `build-snap-T536b` (`taskctl snapshot T536b`; interp.ax = HEAD + patch, which is byte-identical
  to the main tree; axiomc reused, sha256 0171e6b0…): `axtest -j 2 ui/comptime std/async/abort_worker_panic` →
  **TOTAL 50 PASS 49 FAIL 1**, WEAK-NATIVE 0. The only failure, `ui/comptime/static_err.ax`
  (`// requires: axiom0-internal`, expects AX_TYPE_UNSUPPORTED_IN_BOOTSTRAP), predates T536b: it also fails with the
  unmodified HEAD compiler (`_workspaces/artifacts/compiler-cache/axiomc2_O1_0bc1176874b5f3bb.exe`). Both
  `qa_t575_*_err.ax` files and all 8 `abort_worker_panic` tests (including QA's 3) pass in every leg.

STATUS: COMPLETE round=1
