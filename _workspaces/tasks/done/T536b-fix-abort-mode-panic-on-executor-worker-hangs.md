---
id: T536b
title: Fix — under --panic abort a panic on a multi-threaded Executor worker hangs the process instead of exiting 101
phase: P13-low-level-systems-unsafe-frees
owner: axiom-stdlib
reviewer: axiom-qa
model: opus
gate_model: sonnet
depends: [T536]
priority: 31
status: done
attempts: 1
paths: [std/sys/windows/thread.ax, std/thread/mod.ax, std/async/executor.ax, tests/std/async/abort_worker_panic, compiler/interp/interp.ax, tests/ui/comptime/qa_t575_handle_names_err.ax, tests/ui/comptime/qa_t575_std_audit_err.ax]
locks: [compiler/interp/oracle.ax]
spec: [spec/decisions/ADR-0063-async-task-panic-payload-accessor.md, spec/SPEC-34-executors-fibers.md, spec/SPEC-54-panic-unwinding.md, spec/SPEC-32-threads-sync.md, _workspaces/reports/T536-report.md]
covers: [REQ-ASY-051]
started: 2026-12-20 04:47:11
finished: 2026-12-20 07:48:34
---
# T536b — Abort-mode panic on an `Executor` worker terminates the process with 101

## Goal
Under `--panic abort` (the default), a panic inside a task polled on a worker thread of the multi-threaded
`Executor` terminates the whole process with exit code 101 after the panic message (SPEC-34 AXS-EXEC-007 item 1,
REQ-ASY-051), in the interpreter and native O0/O1. Today the message is printed, the worker thread ends, and the
joiner waits forever: the thread runtime's per-thread containment (T538, `win_thread_panic_contain` in
`std/sys/windows/thread.ax`) treats the worker like a user `thread.spawn` thread. Found by T536 (report Follow-up 3).

Repro: `Executor.new(2)`, `exec.spawn(f)` where `f.poll` divides by a zero field, `h.join_blocking()` -> hangs.
Expected: stderr `panic: division by zero`, exit 101, no further output.

## Scope
- Decided mechanism (ADR-0063 §3): executor worker threads opt out of the thread runtime's per-thread panic
  containment, so the panic hook returns and `axiom_panic` exits the process with 101. Under `--panic unwind` the
  `catch_unwind` in `tcb_poll_fn` (T536) catches first and containment is never reached, so unwind behaviour is
  unchanged. Provide the opt-out in the thread runtime (a per-slot flag set at spawn, or a spawn variant; engineer's
  choice, documented in `std/sys/windows/thread.ax`) and use it in `std/async/executor.ax` where workers are spawned
  (`worker_thread_main`, via `std.core.host.thread_spawn` today: if workers are not runtime-owned slots, make the
  hook's "not owned by the runtime -> return" path apply to them explicitly and say so).
- The interpreter must give the same result: if its thread model contains a panic on a spawned host thread, apply the
  same opt-out there (`compiler/interp/interp.ax` / `oracle.ax`, locked).
- User `std.thread.spawn` threads keep T538 containment (join returns `Err`): `tests/std/thread/native_panic_hook`
  and `tests/run/panic_hook_slot` unchanged.
- Tests `tests/std/async/abort_worker_panic/` (interp, native, native-O1, exact stderr / `exit: 101`, timeout guard):
  the repro; panic on a worker while another task is mid-flight; panic inside a `TaskGroup` child on `Executor`;
  `--panic unwind` counterpart where the joiner sees `Panicked` and the process exits 0.

## Acceptance
- [ ] All tests above pass in all legs with no timeout; `WEAK-NATIVE 0`; mutation proof in the QA file.
- [ ] `tests/std/async/**`, `tests/std/thread/**`, `tests/run/panic_hook_slot`, `tests/conformance/p11/e11_5_executors`,
  `tests/conformance/p11/e11_3_threads_sync`, `tests/perf/p11_executor` pass.
- [ ] Gate per axiom-qa.md "Per-task gate scope"; failing ids ⊆ baseline.
- [ ] Report `_workspaces/reports/T536b-report.md` with an exact `## Files changed`.

## Out of scope
- Task-boundary capture under unwind (T536), async-lowering drops (T536a), the `axiom_panic` linker stub itself
  (`compiler/link`), `docs/`.

## Notes
- Depends on T536 because both edit `std/async/executor.ax` and the unwind counterpart needs T536's capture.
- All Axiom source uses canonical syntax (`axiom-syntax`).

## Log
- 2026-12-17 created by architect (T536 unblock, ADR-0063 §3; T536 report Follow-up 3)
- 2026-12-20 04:47:11 started (attempt 1) T536b-impl
- 2026-12-20 07:48:34 accepted by QA -> done
