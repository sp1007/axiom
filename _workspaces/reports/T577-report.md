# T577 report â€” `catch_unwind` in the interpreter when a `@lang("host_intrinsic")` fn is present (Box local case included)

## Root cause
Not a symbol / function-index lookup problem. `eval_call_into` (`compiler/interp/interp.ax`) sends a top-level run to the
cooperative thread scheduler (`sched_run_main`) whenever `program_uses_host_threads` is true, i.e. whenever the HIR
contains any `@lang("host_intrinsic")` function whose name is a host thread intrinsic (`thread_yield`, `thread_spawn`,
`futex_wait`, ...). Every program importing `std.core.host` (so `std.alloc.box`, `Vec`, `String`, `std.asyn`, ...) runs
under the scheduler, which steps threads block by block in `sched_step_thread` and never goes through
`exec_mir_body` / `interp_try_eval_panic_intrinsic`. In `sched_step_thread`, `catch_unwind` (an `@intrinsic` fn) took the
generic `@intrinsic` branch: `interp_eval_host_intrinsic` and `eval_core_intrinsic` do not know it, and the fallback
(building the placeholder body of the intrinsic) ends in `INTERP_MSG_PANIC_UNRESOLVED_CALL` ("unresolved function
call", exit 101). `catch_unwind` was only implemented in `exec_mir_body`'s call path (T522). The `Box` repro of T524 is the same root (std.alloc.box imports std.core.host).

A second, latent gap was in the same place: the scheduler had **no unwinding at all** â€” on a panic it dropped every
frame of the thread with `frame_cleanup` (which frees storage but runs no destructor) without executing the MIR
cleanup blocks. So even with `catch_unwind` dispatched, `--panic unwind` would have skipped all `Drop`s (T536's
`local_panic_unwind_drop_order` needs them, as do the Box tests).

## Fix (`compiler/interp/interp.ax` only)
Under the scheduler, `catch_unwind` and unwinding now follow the same rules as `exec_mir_body`:
- `sched_try_panic_intrinsic_call` (called in the `sched_step_thread` call path right after callee resolution):
  `catch_unwind<T>(f)` pushes the frame of `f` as a **boundary frame** (`SchedFrame.catch_*`: destination, `Err`
  offset, the thread's previous unwind state). The callee runs as ordinary scheduler frames, so it can yield, block on a
  futex, spawn, etc. (needed by T536's multi-threaded executors). On `return` the value is copied to `dest + ok_off`
  and `Ok` is tagged. `resume_unwind` raises the panic through the existing helper.
- Unwinding per thread (`SchedThread.unw_*`): `sched_handle_child_panic_if_any` first calls `sched_begin_unwind`
  (`--panic unwind`, not fatal): the thread takes over the panic message, the shared `ctx` panic state is restored, and
  `sched_unwind_route` moves the thread to the cleanup block of the failed terminator (`assert_unwind` / `call_unwind`).
  Cleanup blocks run step by step like ordinary code (destructor calls push frames). `MIR_CLEANUP_RESUME` leaves the
  frame and continues with the caller's `call_unwind`; a failed statement / builtin call / switch / unresolved callee
  leaves the frame without its own cleanup (`sched_handle_panic_leave_frame`, exactly as `exec_mir_body` breaks out);
  a `drop_in_place` builtin call in the caller also leaves the caller (as `exec_mir_body`). Reaching the boundary
  frame writes `Result.Err(PanicError{message,...})` and resumes the caller after the call; an FFI panic adapter
  returns its code; leaving the last frame re-raises the panic through the previous thread-death path
  (`sched_thread_panic_death`, the old body of `sched_handle_child_panic_if_any`). `FFI_ABORT` /
  `DOUBLE_PANIC_ABORT` cleanup blocks abort with the same messages as `exec_mir_body`.
- Nested boundaries (a `catch_unwind` inside a destructor running during unwinding) save and restore the thread's
  unwind state in the boundary frame.
- `interp_try_eval_panic_intrinsic` was refactored to share two helpers with the scheduler:
  `interp_catch_result_layout` and `interp_catch_write_err` (same code, moved).
- `--panic abort`: the boundary frame is pushed the same way; a panic is fatal and takes the unchanged death path.

Behaviour change outside catch_unwind (intended, now matches native and the non-scheduler oracle): an **uncaught**
panic under `--panic unwind` in a scheduler program now runs the cleanup blocks of the thread's frames before the
thread dies / the program fails; previously no destructor ran.

### interp.ax hunks (for a T577-only snapshot)
The exact T577 change against HEAD 47f20ea1 is `_workspaces/T577-interp.patch` (`git apply` it on a clean HEAD copy;
scratch file, not part of the change set). In the main working tree it was applied on top of T557's uncommitted
hunks, which are untouched: T557 = the hunk at the `use compiler.interp.exec.reflect.*` lines (~388-389) and the
`@reflect_intrinsic` block in `eval_call_into` (~3325-3333). Every other hunk of `compiler/interp/interp.ax` is T577
(main-tree line numbers):
- ~8173-8232: new `interp_catch_result_layout`, `interp_catch_write_err`;
- ~8284 and ~8329: `interp_try_eval_panic_intrinsic` uses the two helpers;
- ~8382-8392: `SchedFrame.catch_*` fields; ~8426-8434: `SchedThread.unw_*` fields;
- ~8599-8605: `sched_push_frame` resets the boundary fields;
- ~9364-9600: T577 section (`sched_is_unwind_mode` ... `sched_try_panic_intrinsic_call`, new
  `sched_handle_child_panic_if_any` wrapper, `sched_handle_panic_leave_frame`); ~9609-9746: old handler renamed
  `sched_thread_panic_death`;
- `sched_step_thread`: ~9842, ~9940, ~10000, ~10011, ~10021 (leave-frame variant of the panic handler),
  ~9906-9919 (Ok tagging on return of the boundary frame), ~10028-10032 (catch/resume dispatch), ~10180-10215
  (cleanup-block end: resume / FFI abort / double-panic abort).

## Files changed
- compiler/interp/interp.ax
- tests/run/catch_unwind_host_intrinsic/declared_unused.ax
- tests/run/catch_unwind_host_intrinsic/called_before_and_inside.ax
- tests/run/catch_unwind_host_intrinsic/several_host_fns.ax
- tests/run/catch_unwind_host_intrinsic/caught_panic_unwind.ax
- tests/run/catch_unwind_host_intrinsic/generic_poll_thread_local.ax
- tests/run/catch_unwind_host_intrinsic/spawned_thread_catch.ax
- tests/run/catch_unwind_box/box_local_ok.ax
- tests/run/catch_unwind_box/box_local_panic_unwind.ax
- tests/run/catch_unwind_box/box_nested_struct_option.ax
- tests/run/catch_unwind_box/vec_string_locals.ax
- tests/run/catch_unwind_box/generic_and_nested_catch.ax
- tests/run/catch_unwind_box/fn_pointer_in_struct.ax
- tests/conformance/p13/e13_5_panic_unwinding/unwind_box_local_catch_run.ax
- _workspaces/reports/T577-report.md

## Tests
Built in a clean worktree `build-T577` (HEAD 47f20ea1 + the files above): `python tools/build_axiomc.py --out build`
-> `FIXED-POINT (O1) OK` (sha256 d2f39252a6d9b5ec...), `STAGE0-GUARD OK`, `BUILD-AXIOMC OK`. All runs `-j 2 --no-cache`
with `build/axiomc.exe`:
- Repro (host_intrinsic): `declared_unused.ax` exit 3 in interp, native, native-O1. Box repro: `box_local_ok.ax`
  exit 0 in all three legs.
- `run/catch_unwind_host_intrinsic/ run/catch_unwind_box/ conformance/p13/e13_5_panic_unwinding/`: TOTAL 110 PASS 108
  FAIL 2 on the first pass (the 2 = native legs of the first `box_nested_struct_option`, see Deviations); after the
  rewrite `box_nested_struct_option` 3/3. All other e13_5 tests (incl. the T576 ones) unchanged and passing;
  `unwind_box_local_catch_run.ax` passes in all three legs without `xfail` / `native-after`. WEAK-NATIVE 0.
- Regression groups `run/box_typed run/drop run/drop_arm_scope run/drop_in_place_glue run/panic_ run/interp_
  run/int128_interp run/catch_unwind run/concurrency std/thread conformance/p13/e13_5`: TOTAL 689 PASS 689, WEAK-NATIVE 0.
- `std/async/ conformance/p11/ std/sync std/asyn` (HEAD std): TOTAL 402 PASS 402, WEAK-NATIVE 0.
- Selfhost groups bundling `compiler/interp` (`selfhost/interp/ selfhost/interp_opt/
  selfhost/backend/qa_backend_interp selfhost/driver/qa_driver_full_interp`): TOTAL 17 PASS 16 FAIL 1 â€” the one
  failure was `qa_driver_full_interp [native-O1]`, "`axiom0 build` died with status 3221225477" while the machine was
  out of memory (another process reported "Starting the CLR failed with HRESULT 80004005" at the same moment). Rerun
  alone (`-j 1 --no-cache selfhost/driver/qa_driver_full_interp`): TOTAL 3 PASS 3. WEAK-NATIVE 0.
- Not run here: the mutation proof (QA file, per acceptance) and `tools/taskgate.py`.

### T536 unblock proof (not committed)
In the scratch worktree, the parked `_workspaces/parked/T536-wip/` files were overlaid at their relative paths (BASE
5e9538e3; `std/async` is unchanged between BASE and HEAD) and `axtest.py --filter std/async/ -j 2 --no-cache` was run:
**TOTAL 199 PASS 199 FAIL 0, WEAK-NATIVE 0** (T536 reported 156/199 with 43 `[interp]` failures: 25 `unresolved
function call`, 18 worker-death timeouts). No `[interp]` leg fails; `local_panic_unwind_drop_order`,
`group_child_panic_unwind` and `abort_mode_task_panic_exits` pass in all legs. The overlay was then reverted.

## Deviations
- Scope item "Box nested in a struct and in an Option ... with a panic inside (`--panic unwind`)": the interpreter
  handles it (exact expected output), but the **native** image of that program fails to load
  (`STATUS_DLL_NOT_FOUND`, 0xC0000135): under `--panic unwind`, a `Box<Tok>` (Tok with `Drop`) stored inside an
  aggregate (struct field or `Option`) makes the native build import an unresolved `Box.dll` (objdump: `DLL Name:
  Box.dll`) â€” the residue of the bare-`Box` drop-glue bug of T514k on the unwind cleanup path. Minimal repro
  (`axiomc build x.ax --panic unwind`; without `--panic unwind` the import is absent and the program runs):
  ```
  use std.alloc.box.Box
  use std.alloc.box.box_new
  struct Tok { id: i32 }
  impl Drop for Tok { fn drop(self: mut_view<Tok>) { print("drop\n"); } }
  struct Holder { b: Box<Tok>, tag: i32 }
  fn main() -> i32 { let h = Holder { b: box_new(Tok { id: 1 }), tag: 1 }; h.tag - 1 }
  ```
  This is native codegen (outside T577's paths, task says native is out of scope). `box_nested_struct_option.ax` was
  therefore written without the panic (normal path, two boundary calls, all three legs pass); the panicking variant
  is a follow-up for the architect: a native task fixing the `Box.dll` import, which should add
  `tests/run/catch_unwind_box/box_nested_struct_option_unwind.ax` (same program with `--panic unwind` and a division by
  zero after both boxes are built; interp output `built\ndrop tok 2\ndrop tok 1\ncaught\n...`). No `native-after`
  directive was used because no task id exists for it yet.
- The fix is in the scheduler path, not in `find_func_by_symbol` / `eval_call_into` as suspected; no change to
  `frame.ax`, `value.ax` or `mir/drop.ax` was needed.

## Follow-ups
1. Native: `Box.dll` import under `--panic unwind` for a `Box<T: Drop>` inside a struct / `Option` (repro above).
2. T536 can be rerun unchanged on top of this change (proof above).

STATUS: COMPLETE round=0
