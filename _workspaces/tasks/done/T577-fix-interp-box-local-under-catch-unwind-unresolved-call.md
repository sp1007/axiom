---
id: T577
title: Fix — MIR interpreter reports `unresolved function call` for catch_unwind whenever a @lang(host_intrinsic) fn is in the program (Box local case included)
phase: P13-low-level-systems-unsafe-frees
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: sonnet
depends: [T524]
priority: 12
status: done
attempts: 1
paths: [compiler/interp/interp.ax, compiler/interp/frame.ax, tests/run/catch_unwind_box, tests/run/catch_unwind_host_intrinsic, tests/conformance/p13/e13_5_panic_unwinding/unwind_box_local_catch_run.ax]
locks: [compiler/interp/value.ax, compiler/mir/drop.ax]
spec: [spec/SPEC-54-panic-unwinding.md, spec/SPEC-12-drop.md, spec/decisions/ADR-0063-async-task-panic-payload-accessor.md, _workspaces/reports/T536-report.md, _workspaces/reports/T524-report.md, _workspaces/reports/T524-qa.md]
covers: []
started: 2026-12-17 15:07:18
finished: 2026-12-18 01:13:05
---
# T577 — Interpreter: `Box` local in a `catch_unwind` callee

## Goal
The MIR interpreter (the semantic oracle) runs a function that owns a `Box<T>` local when that function is reached
through `std.panic.catch_unwind`, exactly as native code and as the interpreter does for a direct call. Today it stops
with `panic: unresolved function call` (exit 101) even though nothing panics; native is correct. Found by T524 (report
Follow-up 2; QA reproduced it in `build-snap-T524`, table entry `INTERP_MSG_PANIC_UNRESOLVED_CALL`).

Minimal repro (`axiomc run x.ax`, expected exit 0 after the fix; today exit 101):

```
use std.panic.catch_unwind
use std.core.result.Result
use std.alloc.box.Box
use std.alloc.box.box_new
struct Tok { id: i32 }
fn work() -> i32 { let b: Box<Tok> = box_new(Tok { id: 9 }); return 1; }
fn main() -> i32 {
    match catch_unwind<i32>(work) { Result.Ok(_) => return 0, Result.Err(_) => return 2 }
}
```

The same `work` called directly or through an `fn() -> i32` pointer works.

**Widened root (T536 unblock, ADR-0063).** T536 bisected the real trigger: `catch_unwind` fails in the interpreter
whenever the program contains any `@lang("host_intrinsic")` function — the `Box` repro above pulls one in through
`std.core.host`. A module with a single `@lang("host_intrinsic") pub fn thread_yield() {}` is enough; an `@intrinsic`
host function or a plain function is not. Generic arguments, the caller's module, fn-pointer reachability and the
`--panic` mode are irrelevant. Minimal repro (interp today: exit 101 `panic: unresolved function call`; native: exit 3;
expected after the fix: exit 3 in every leg):

```
use std.panic.catch_unwind
use std.core.result.Result
use std.core.host.thread_yield

fn probe() -> u32 { 3u32 }

fn main() -> i32 {
    match catch_unwind<u32>(probe) { Result.Ok(v) => v as i32, Result.Err(_) => 100 }
}
```

Suspected path (T536 report, not diagnosed): `interp_try_eval_panic_intrinsic` / `find_func_by_symbol` ->
`eval_call_into` in `compiler/interp/interp.ax` (e.g. a symbol / function-index lookup that is offset or shadowed by
host_intrinsic declarations). This task gates T536 (every `std.async` program polls tasks through `catch_unwind` once
T536 lands), so it runs next. Working hypothesis (T524 report, to be
confirmed or refuted by the engineer): the callees of a function reachable only as the argument of the `catch_unwind`
intrinsic (Box `drop` / dealloc glue) are not instantiated or registered for the interpreter, so
`find_func_by_symbol` / the call path reports an unresolved call. The fix belongs to wherever that registration or
lookup happens; state the real root cause in the report.

## Scope
- First the widened root: reproduce the host_intrinsic repro above, find and fix the root cause, and add it plus its
  neighbours to `tests/run/catch_unwind_host_intrinsic/` (host_intrinsic fn declared but unused; called before and
  inside the `catch_unwind` callee; several host_intrinsic fns from `std.core.host`; caught panic in the callee under
  `--panic unwind`; generic `catch_unwind<Poll<T>>`-shaped callee reading a `@thread_local` cell, as T536's trampoline
  does). Then confirm the `Box` repro is the same root, or fix its own cause.
- Reproduce, find the root cause, fix it in the interpreter call path (`compiler/interp/interp.ax`,
  `compiler/interp/frame.ax`). A fix in `compiler/mir/drop.ax` or `compiler/interp/value.ax` is allowed (locked).
  If the cause is outside these files (driver instantiation set, monomorphization), block the task with the exact
  file list instead of working around it in the interpreter.
- Cover the neighbours of the repro, since one root cause usually hides siblings: `Box` local in a callee reached
  through `catch_unwind` with and without a panic inside (`--panic unwind`, drop of the Box on unwind), a `Box`
  nested in a struct and in an `Option`, `Vec` / `String` locals (heap-owning std types) in the same position,
  `catch_unwind` of a generic function, `catch_unwind` of a function that itself calls `catch_unwind`, and a callee
  reached through a closure or `fn` pointer stored in a struct.
- Add the `Box<Tok>`-under-unwind test to the T524 suite that was left out for lack of this fix:
  `tests/conformance/p13/e13_5_panic_unwinding/unwind_box_local_catch_run.ax` (a `Box` with a counting `Drop` payload:
  drop once on the normal path, drop once when a callee panics and is caught, no double drop, exact stdout, `exit: 0`,
  interp / native / native-O1).

## Acceptance
- [ ] The host_intrinsic repro exits 3 in the interpreter, native -O0 and native -O1; `tests/run/catch_unwind_host_intrinsic`
  covers each neighbour listed in the scope with exact `stdout:` / `exit:`, `WEAK-NATIVE 0`.
- [ ] Unblock proof for T536 (recorded in the report, not committed): in a scratch snapshot, overlay the parked
  T536 work `_workspaces/parked/T536-wip/` (files at their relative paths) and run
  `axtest.py --filter std/async/ -j 2 --no-cache`: no `[interp]` leg fails with `unresolved function call` or with a
  worker-death timeout. State the result; remaining failures, if any, are named with their cause.
- [ ] The `Box` repro above exits 0 in the interpreter, native -O0 and native -O1; regression tests in
  `tests/run/catch_unwind_box` cover each neighbour listed in the scope, each with exact `stdout:` / `exit:` and the
  runner's interp-vs-native agreement, `WEAK-NATIVE 0`.
- [ ] `unwind_box_local_catch_run.ax` passes in all three legs without `xfail` / `native-after`; the other 27+ tests of
  `tests/conformance/p13/e13_5_panic_unwinding` (including the four that T576 updates) are unchanged by this task.
- [ ] `tests/run/box_typed`, `tests/run/drop`, `tests/run/panic`, `tests/interp` (or the groups in use for the
  interpreter) and the selfhost groups that bundle `compiler/interp` pass.
- [ ] Mutation proof in the QA file: break one expectation in the new conformance test and show interp and native FAIL.
- [ ] `python tools/build_axiomc.py` reaches `FIXED-POINT (O1) OK`.
- [ ] Report `_workspaces/reports/T577-report.md` with the root cause and an exact `## Files changed`.

## Out of scope
- The text of `panic("...")` (T576, which also edits `compiler/interp/value.ax`; the shared lock serialises the two);
  changing native behaviour (native is correct); editing `docs/` or `bootstrap/axiom0/`.

## Notes
- `compiler/interp/interp.ax` is a path here and a lock of T576, so the two tasks never run at the same time.
- All Axiom source and examples use canonical syntax (`axiom-syntax`).

## Log
- 2026-12-17 created by architect (follow-up of T524, accepted as ff07b51d)
- 2026-12-17 architect (unblock of T536, ADR-0063): scope widened to the root cause — catch_unwind with any @lang(host_intrinsic) fn present (T536 repro) + tests/run/catch_unwind_host_intrinsic + unblock proof with the parked T536 WIP; priority 24 -> 12, model opus; T536 depends on this task
- 2026-12-17 15:07:18 started (attempt 1) 
- 2026-12-18 01:13:05 accepted by QA -> done
