---
id: T587
title: Investigate and fix — interpreter reports `AX_UNSAFE_INTERP_UB: out-of-bounds pointer access` when a spawned thread dereferences an 8-byte `heap_alloc` context
phase: P13-low-level-systems-unsafe-frees
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T577, T557]
priority: 60
status: done
attempts: 1
paths: [compiler/interp/interp.ax, compiler/interp/value.ax, tests/run/interp_thread_ctx]
spec: [spec/SPEC-32-threads-sync.md, spec/SPEC-20-self-host.md, _workspaces/reports/T577-qa.md]
covers: [REQ-CONC-081]
started: 2026-12-20 15:52:59
finished: 2026-12-20 17:01:34
---
# T587 — 8-byte thread context in the interpreter

## Goal
`thread_spawn(entry, ctx, 0)` where `ctx = heap_alloc(8, 8)` and `entry` reads or writes exactly 8 bytes through `ctx`
runs cleanly in the interpreter, as it does natively. Observed by T577 QA (Follow-up 4): the program prints its result
and then the interpreter ends with `AX_UNSAFE_INTERP_UB: out-of-bounds pointer access` at the `thread_spawn` line,
exit 1; with `heap_alloc(64, 8)` the same program is clean. Probably the spawn path (or `oracle_on_thread_spawn`, the
thread context hand-off, the TKPR ctx marker that `std/sys/windows/thread.ax` reads at `ctx[0]`) reads or writes more
than 8 bytes of the context. If the investigation shows the defect is in the test program (it reads past the
allocation) and not in the interpreter, the task closes with that finding in the report and a `ui` or `run` test that
documents the correct diagnostic.

## Scope
- Reproduce first: write `tests/run/interp_thread_ctx/ctx8_deref.ax` (spawn one thread with an 8-byte context holding an
  `i64`, the thread doubles it in place and returns, main joins and prints the value; expected stdout
  `ctx=42\n`, exit 0, native and interp equal) and run it on the current `compiler/interp`. Reduce until the cause of
  the out-of-bounds report is known (what address, what size, which interpreter operation).
- Fix the interpreter (`compiler/interp/interp.ax`, `compiler/interp/value.ax`) without weakening the bounds check
  for user programs: a real out-of-bounds access must still be reported (add a `ui`/`run` test that reads 9 bytes
  from an 8-byte context and still reports UB).
- Neighbours (interp, native, native-O1; exact stdout): context sizes 1, 8, 16, 24 bytes; two threads sharing one
  8-byte context through atomics; a `heap_free` of the context after `thread_join`.

## Acceptance
- [ ] `ctx8_deref.ax` and the neighbours pass in all three legs with exact stdout, WEAK-NATIVE 0; the read-9-bytes
  test still reports `AX_UNSAFE_INTERP_UB` in the interpreter; mutation proof in the QA file.
- [ ] `tests/run/concurrency`, `tests/std/thread`, `tests/std/async`, `tests/run/catch_unwind_host_intrinsic`,
  `tests/selfhost/interp` pass (selfhost bundles are produced by the harness, do not list them).
- [ ] Gate per axiom-qa.md "Per-task gate scope"; failing ids ⊆ baseline; `tools/build_axiomc.py` reaches
  `FIXED-POINT (O1) OK`.
- [ ] Report `_workspaces/reports/T587-report.md` with the root cause (or the proof that it is the program) and an exact
  `## Files changed`.

## Out of scope
- Scheduler unwinding (T577), native thread runtime, `docs/`, `bootstrap/axiom0/`.

## Notes
- Depends on T557 only so that two tasks never edit `compiler/interp/interp.ax` at the same time (T557 holds
  uncommitted hunks there); it is not a semantic dependency.
- Not a P13 gate blocker on its own (interpreter-only, native is correct); it stays a dependency of T313 so that the
  oracle and the native image agree for the thread-context pattern the thread conformance tests use.
- All Axiom source uses canonical syntax (`axiom-syntax`).

## Log
- 2026-12-18 created by architect (T577 follow-up: QA Follow-up 4, minor/uncertain)
- 2026-12-20 15:52:59 started (attempt 1) T587-impl
- 2026-12-20 17:01:34 accepted by QA -> done
