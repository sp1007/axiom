---
id: T536
title: E13.5 — async task panic capture via catch_unwind in group_poll_fn / tcb_poll_fn (replaces cooperative task_panic)
phase: P13-low-level-systems-unsafe-frees
owner: axiom-stdlib
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T523, T422c, T577]
priority: 174
status: done
attempts: 1
timeout_min: 600
paths: [std/async, tests/std/async/panic_capture]
spec: [spec/decisions/ADR-0063-async-task-panic-payload-accessor.md, spec/decisions/ADR-0042-architect-inbox-1-baseline-admissions-and-followups.md, _workspaces/reports/T536-report.md, spec/SPEC-34-executors-fibers.md, spec/SPEC-33-async.md]
covers: [REQ-ASY-019]
started: 2026-12-19 22:14:09
unblocks: 1
finished: 2026-12-20 02:02:43
---
# T536 — Async task panic capture through unwinding

## Goal
A real `panic` inside a spawned task is captured at the task boundary and surfaces as `TaskResult.Panicked` on join /
in the `TaskGroup`, the worker thread keeps running, and drops of the task's frames run in reverse order (SPEC-34,
REQ-ASY-019; ADR-0042 §2). Replaces the cooperative `task_panic(cx)` mechanism of T422.

## Scope
- `group_poll_fn` and `tcb_poll_fn` wrap the poll call in `std.panic.catch_unwind` (T522 oracle, T523 native landing
  pads); on a caught panic: mark the task `TASK_PANICKED`, store the payload, drop the future, wake the joiner.
- `task_panic(cx)` stays as a documented explicit API (decided, ADR-0063 §2).
- `TaskResult.Panicked` / `TaskError.Panicked` stay payload-less; the payload is exposed through
  `TaskHandle.panic_error()`, `LocalTaskHandle.panic_error()`, `TaskGroup.failure_panic()`, `task_panic_error(raw)`
  (decided, ADR-0063 §1; SPEC-34 AXS-EXEC-007 note).
- **Start from the parked work** `_workspaces/parked/T536-wip/` (attempt 1; files at their repo-relative paths, diff
  `std-async.diff` against the commit in `BASE`): copy it back into `std/async/` and `tests/std/async/panic_capture/`,
  rebase on HEAD if `std/async` moved, then re-run. Delete the parked directory in the same change set once landed
  (list the removal in `## Files changed`).
- Tests avoid the two cases split off (ADR-0063 §3): no `async fn` that panics after an `.await` (T536a) and no
  abort-mode panic on a multi-threaded `Executor` worker (T536b); the abort-mode test uses `LocalExecutor`.
- Under `--panic abort` the previous behaviour (process abort) is kept and tested.
- Tests `tests/std/async/panic_capture/*` (interp, native, native-O1, `--panic unwind`; exact `// stdout:`): panicking
  child in a group, sibling continues, joiner sees `Panicked`, destructor order printed; abort-mode counterpart.

## Acceptance
- [ ] Tests pass in all modes (interp included); existing `tests/std/async/**`, `tests/conformance/p11/e11_5_executors`
  and `tests/perf/p11_executor` pass in all legs (the interp legs are the ones T577 unblocks); WEAK-NATIVE 0.
- [ ] Gate per axiom-qa.md "Per-task gate scope"; failing ids ⊆ baseline.
- [ ] Report `_workspaces/reports/T536-report.md` with exact `## Files changed`.

## Out of scope
- Unwinding machinery itself (T522, T523), `compiler/`, `docs/`.

## Notes
- Placed in P13 (after T523) because P11 has no unwinding; ADR-0042 §2 option (c).

## Log
- 2026-11-13 created by axiom-architect (ADR-0042 §2; T422 decision 4)
- 2026-12-17 05:01:08 started (attempt 1) 
- 2026-12-17 06:00:56 block: interp catch_unwind fails when any @lang(host_intrinsic) fn present (T577 root, broader); 2 new bugs: async fn locals not dropped on panic after await (native), abort-mode panic on MT worker hangs
- 2026-12-17 architect unblock (ADR-0063): root is the interpreter (catch_unwind with any @lang(host_intrinsic) fn) -> T577 widened, priority 12, T536 depends on T577. Decisions: task_panic(cx) kept; payload-less Panicked variants accepted (payload via panic_error()/failure_panic(), SPEC-34 note). Extra bugs split: T536a (async fn locals not dropped on panic after await, compiler/mir/async_lower.ax) and T536b (abort-mode panic on MT Executor worker hangs); both depend on T536, T536 does not wait for them, T313 depends on both. WIP of attempt 1 parked at _workspaces/parked/T536-wip/ (std/async/{task,executor,group,mod}.ax, tests/std/async/panic_capture/*, std-async.diff, BASE); main tree restored. Re-run reuses it.
- 2026-12-17 06:04:41 unblocked (cycle 1) 
- 2026-12-19 22:14:09 started (attempt 1) T536-impl
- 2026-12-20 02:02:43 accepted by QA -> done
