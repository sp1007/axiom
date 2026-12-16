---
id: T577
title: Fix — MIR interpreter reports `unresolved function call` for a `Box` local inside a function called through catch_unwind
phase: P13-low-level-systems-unsafe-frees
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T524]
priority: 24
status: todo
attempts: 0
paths: [compiler/interp/interp.ax, compiler/interp/frame.ax, tests/run/catch_unwind_box, tests/conformance/p13/e13_5_panic_unwinding/unwind_box_local_catch_run.ax]
locks: [compiler/interp/value.ax, compiler/mir/drop.ax]
spec: [spec/SPEC-54-panic-unwinding.md, spec/SPEC-12-drop.md, _workspaces/reports/T524-report.md, _workspaces/reports/T524-qa.md]
covers: []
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

The same `work` called directly or through an `fn() -> i32` pointer works. Working hypothesis (T524 report, to be
confirmed or refuted by the engineer): the callees of a function reachable only as the argument of the `catch_unwind`
intrinsic (Box `drop` / dealloc glue) are not instantiated or registered for the interpreter, so
`find_func_by_symbol` / the call path reports an unresolved call. The fix belongs to wherever that registration or
lookup happens; state the real root cause in the report.

## Scope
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
- [ ] The repro above exits 0 in the interpreter, native -O0 and native -O1; regression tests in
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
