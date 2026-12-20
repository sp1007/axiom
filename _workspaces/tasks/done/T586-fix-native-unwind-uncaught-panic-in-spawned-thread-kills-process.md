---
id: T586
title: Fix — native `--panic unwind`: a panic that escapes a spawned thread exits the whole process with status 127 instead of being contained and reported by `join`
phase: P13-low-level-systems-unsafe-frees
owner: axiom-backend
reviewer: axiom-qa
model: opus
gate_model: sonnet
depends: [T577, T585, T536b]
priority: 35
status: done
attempts: 1
paths: [std/sys/windows/thread.ax, std/thread/mod.ax, compiler/link/import.ax, tests/run/thread_panic_unwind]
locks: [std/core/host.ax]
spec: [spec/SPEC-54-panic-unwinding.md, spec/SPEC-32-threads-sync.md, spec/decisions/ADR-0063-async-task-panic-payload-accessor.md, _workspaces/reports/T577-qa.md]
covers: [REQ-CONC-037, REQ-CONC-081, REQ-ERR-049]
started: 2026-12-20 07:49:10
finished: 2026-12-20 10:39:08
---
# T586 — Contain an uncaught panic of a spawned OS thread under `--panic unwind`

## Goal
Decided semantics (SPEC-54 AXS-PAN-004 item 3, REQ-CONC-037 / REQ-CONC-081 / AFAIL-48..49): under `--panic unwind` a
panic that is not caught inside a spawned OS thread is a **thread death, not a process exit**. The unwinder runs the
`Drop`s of every frame of that thread up to its entry (inner to outer), the thread ends, the joiner observes an explicit
failure (`std.thread` `JoinHandle.join()` returns `Err(ThreadPanic)` carrying the message; the raw
`std.core.host.thread_join` returns a nonzero status), and the parent and unrelated threads keep running. This is the
behaviour of the interpreter (before and after T577), of native `--panic abort` (T538 `win_thread_panic_contain`), and
of the SPEC text; only native `--panic unwind` deviates. The process exits 101 only when the panic reaches `main`
(AXS-PAN-004 item 1). Today the native image prints the thread's destructors and then terminates the whole process with
status 127 (unhandled SEH exception outside `__ax_main_guard`, which guards `main` only), so `join` never returns and
`drop main` never prints. Found by T577 QA (Follow-up 2); repro
`_workspaces/artifacts/t577qa/qa_diff_thread_uncaught_panic_unwind.ax`.

## Scope
- Give every thread started by the runtime a root guard, the thread analogue of `__ax_main_guard`: the thread's entry
  (the trampoline in `std/sys/windows/thread.ax`, or a linker-provided `__ax_thread_guard` next to `__ax_main_guard`
  in `compiler/link/import.ax`, `locks: std/core/host.ax` if the host intrinsic lowering must route through it) runs the
  user entry inside a catch scope. On an uncaught unwind it reads the payload (per thread, T585), marks the slot
  panicked with `ret_val = -101` exactly as `win_thread_panic_contain` does, and ends the thread (`ExitThread(101)` or a
  normal return from the trampoline); the existing slot protocol (`panicked`, `finished`, TKPR ctx bit, detached
  cleanup) is reused, not duplicated. Under `--panic abort` nothing changes (T538 hook path). Record the option chosen
  (std-level `catch_unwind` in the trampoline vs linker-level guard) and the reason in the report.
- `std.thread` (`spawn`, `Builder.spawn`, `scope.spawn`): `join()` returns `Err(ThreadPanic)` whose `message()` is the
  panic message (T585 makes it correct under concurrency); a detached thread that panics is cleaned up without
  affecting the process.
- Executor workers keep the T536/T536b semantics (task-boundary `catch_unwind`; abort-mode worker panic = exit 101);
  do not change `std/async`.
- Tests in `tests/run/thread_panic_unwind/` (interp, native, native-O1; `// flags: --panic unwind`; exact `// stdout:`
  and `// exit:`; no `xfail`):
  - `host_thread_uncaught_diff.ax`: `// test: diff` — the T577 QA repro (`thread_spawn` entry with a `Guard` in
    `entry` and in `leaf`, a division by zero in `leaf`, `thread_join` observed). Expected stdout
    `drop leaf\ndrop entry\njoined\nrc nonzero\ndrop main\n`, exit 0 (the interpreter prints this; confirm first,
    and fix the expectation only if the interpreter prints `rc zero`/different order, in which case the interpreter
    is wrong and a note goes to the report).
  - `std_thread_join_err_message.ax`: `std.thread.spawn(|| { panic("boom") })` -> `join()` is `Err`, message `boom`,
    main prints and exits 0; same with a `Drop` guard inside the closure (guard dropped before join returns).
  - `two_threads_one_panics.ax`: one thread panics, the other completes and returns its value through `join`.
  - `detached_thread_panics.ax`: a detached thread panics, main continues and exits 0 after waiting on a channel/atomic.
  - `thread_panics_inside_catch_unwind.ax`: unchanged behaviour (caught inside the thread: `join()` is `Ok`).
  - `main_uncaught_still_exits_101.ax`: panic in `main` under unwind still exits 101 with `panic: <msg>` on stderr.

## Acceptance
- [ ] The T577 QA repro is a passing `test: diff` (interp == native == native-O1 with the stdout above, exit 0); all
  neighbours pass with exact stdout, WEAK-NATIVE 0; mutation proof in the QA file (one expectation changed -> interp
  and native FAIL).
- [ ] `tests/std/thread`, `tests/run/concurrency`, `tests/std/async`, `tests/conformance/p13/e13_5_panic_unwinding`,
  `tests/run/catch_unwind*` and the T538 abort-mode containment tests pass in all legs.
- [ ] Gate per axiom-qa.md "Per-task gate scope"; failing ids ⊆ baseline; `tools/build_axiomc.py` reaches
  `FIXED-POINT (O1) OK`.
- [ ] Report `_workspaces/reports/T586-report.md` with the root cause, the chosen option and an exact `## Files changed`.

## Out of scope
- The per-thread payload itself (T585), the executor worker policy (T536/T536b), the interpreter, `docs/`,
  `bootstrap/axiom0/`.

## Notes
- Depends on T585 (same runtime blob, and the message the joiner reads must be the thread's own) and on T536b (both
  edit `std/sys/windows/thread.ax` and `std/thread/mod.ax`; T536b decides what the thread runtime does for executor
  workers under abort).
- All Axiom source uses canonical syntax (`axiom-syntax`).
- Gate T313 depends on this task (SPEC-54 AXS-PAN-004 item 3 conformance).

## Log
- 2026-12-18 created by architect (T577 follow-up: QA Follow-up 2; semantics decided = thread death contained, SPEC-54 AXS-PAN-004.3)
- 2026-12-20 07:49:10 started (attempt 1) T586-impl
- 2026-12-20 10:39:08 accepted by QA -> done
