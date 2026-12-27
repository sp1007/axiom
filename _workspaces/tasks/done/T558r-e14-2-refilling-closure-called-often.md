---
id: T558r
title: E14.2 — `w = step(w)` in a closure can be called often and passed as `FnMut`
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T558i, T558m, T558n, T558q]
priority: 14
status: done
attempts: 1
paths: [compiler/own, compiler/traits/solver.ax, compiler/types/check/exprs.ax, compiler/types/types.ax, tests/run/closure_capture, tests/ui/closure_capture]
spec: [spec/SPEC-10-ownership.md, spec/SPEC-11-capability.md, spec/decisions/ADR-0070-closure-captures-keep-the-mode-of-typeck.md]
covers: [REQ-OWNER-014]
timeout_min: 300
started: 2026-12-27 06:26:37
finished: 2026-12-27 12:04:03
---
# T558r — E14.2 — `w = step(w)` in a closure can be called often and passed as `FnMut`

## Goal
The obvious spelling works, as `w = w.next()` does today:
```
let mut w = R { x: 1 };
let mut c = || { w = step(w); };
c(); c();
print_int(w.x as i64);
```
also `drop(w); w = new`, and `twice(|| -> i32 { w = step(w); w.x })` with `fn twice<F: FnMut<i32>>(f: F)`. HEAD refuses these: a variable that is a direct argument of a call is moved into the closure, so it can be called once. Not a safety hole, hence after the Linux tasks.

## The rule (ADR-0070 D5)
1. **Own first.** Capture modes are decided as T558i leaves them. A function that is accepted with them is finished: same meaning and same cost as before this task.
2. **A view only when needed.** When a function is refused because a closure owns a variable that its body refills on every path (second call, use of the variable afterwards, lost `Fn` / `FnMut` bound), the capture is set to `mut_view` on trial and **all ordinary checks of the function, of its closures and of the generic instances that receive
   the closure run again**: moves, capabilities (with T558q), threads and other boundaries (T558m), bounds. No error: the view stays. Any error: the mode goes back to `CAP_MOVE` and the first error is reported, with the help text of T558i.
3. All such closures of a function are tried together, then one by one if that fails.
**No list of ways out.** If a program gets a view that leaves the frame, a general check is incomplete: fix that check (it is wrong for `|| w.x` as well), never add an exception here. Rounds 1 and 2 of T558i failed three times on such a list (`stay_closure` in the parked patch): do not bring it back.
Every change of a mode clears the caches (T558i, `drop_needs_cache_reset`). This is the only place where `capture_set` may write a view over `CAP_MOVE`.

## Work
- The question "is the value put back on every path" needs the walk of the body with the capture by view (`own_capture_moves`): do it on trial only for a closure that is about to be refused.
- Typeck answers bounds first (`satisfies_callable_bound`). For a guessed `CAP_MOVE` whose body assigns to the variable the answer stays open until the modes are final and is asked again (`once_check_use`), with the variable named in the error.
- `--panic unwind`: a body that can panic between the move and the refill stays refused until T558o.

## Acceptance
- [ ] Eight tests from `_workspaces/parked/T558i-round2/new-files.tar`, unchanged: `tests/run/closure_capture/` `refill_arg`, `refill_fn_mut`, `refill_fn_mut_send`, `refill_in_thread`, `refill_paths`, `refill_stays`, `qa_fn_mut_refill`, `unwind_first_abort`; plus those that the report of T558i lists.
- [ ] All tests of T558i, T558m and T558q still pass. `refill_owned_err` becomes a run test; the cases that cannot get a view (thread, returned, stored, `Drop` that starts a thread, `async`) stay refused at the second call.
- [ ] For every program that the compiler accepted before this task, the output is the same (`fuzz.py`, `fuzz_esc.py` with guards and `async`, 40000 programs by `check` and interpreter, 300 native). Accepted new programs drop each value once and print only live values.
- [ ] 80 refilling closures in one function: `check` under 3 s without a conflict, under 10 s with one.
- [ ] `FIXED-POINT (O1) OK`; memgate PASS; the task gate passes; report `_workspaces/reports/T558r-report.md` with exact `## Files changed`.

## Out of scope
- The hidden drop flag under `--panic unwind` (T558o), new closure syntax, `docs/`, `bootstrap/axiom0/`.

## Log
- 2026-12-26 created by architect (unblock-T558i, ADR-0070): the convenience part of T558i
- 2026-12-27 06:26:37 started (attempt 1) T558r-impl
- 2026-12-27 12:04:03 accepted by QA -> done
