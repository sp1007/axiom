---
id: T558i
title: E14.2 — A closure that moves a captured value can be called more than once (repeated drop in safe code)
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T558a, T799p]
priority: 10
status: done
attempts: 1
paths: [compiler/types/check/exprs.ax, compiler/types/types.ax, compiler/own, compiler/mir/async_lower.ax, compiler/mir/drop.ax, compiler/lir/builder.ax, compiler/traits/solver.ax, tests/ui/closure_capture, tests/run/closure_capture]
spec: [spec/SPEC-10-ownership.md, spec/decisions/ADR-0067-move-out-of-views.md, spec/decisions/ADR-0070-closure-captures-keep-the-mode-of-typeck.md]
covers: [REQ-OWNER-014]
timeout_min: 300
unblocks: 1
started: 2026-12-26 11:29:23
finished: 2026-12-26 12:38:58
---
# T558i — E14.2 — A closure that moves a captured value can be called more than once (repeated drop in safe code)


## Goal
Safe code never drops a value twice through a closure. HEAD accepts this and prints `end drop 7 drop 7 drop 7`:
```
struct R { x: i32 }                       // with a Drop that prints "drop <x>"
fn main() -> i32 { let w = R { x: 7 }; let c = |k: i32| w; let a = c(1); let b = c(2); print("end "); 0 }
```
Expected: a compile error at `c(2)`. The same for `{ let z = w; }`, `w.take()`, `z.m(w)`, `{ eat(h.v); eat(h.v) }`, and for more than 64 captures (HEAD loses the rest without a message).

**Rescoped 2026-12-26 (ADR-0070): this task is the safety part only.** Most of it is written: `_workspaces/parked/T558i-round2/` (`product.patch`, `new-files.tar`, `files.txt`). Three checks failed only on the part
that turned an owned capture into a view. That part is taken out here and comes back as T558r in another form.

## The rule (ADR-0070 D1)
The mode that typeck chose changes in one direction: view (or `CAP_COPY` of a value that turns out not to be `Copy`) to `CAP_MOVE`, when the MIR of the body moves the value out and does not put one back on every path.
`CAP_MOVE` is final. **No line of this task may turn `CAP_MOVE` into a view, a `mut_view` or a copy.**

| Closure body | HEAD | After this task |
|---|---|---|
| `w`, `let z = w`, `w.take()` by value, `return w`, a refill on one path only | view, called often: double drop | owns `w`, called once |
| `eat(w)` | owns `w`, called once | the same |
| `w = w.next()`, `let old = w; w = step(old)`, `let old = x; x = Option.None; old`, a swap | `mut_view`, called often, right | the same |
| `w = step(w)`, `drop(w); w = new` | owns `w`, called once, may go to a thread or out of the function | the same, with a better message (T558r accepts more calls) |

## Work
Start: HEAD with T799p in it. `git apply --3way _workspaces/parked/T558i-round2/product.patch` (T799p and perhaps T558q changed `compiler/own`: resolve by hand, keep their changes), and `tar -xf _workspaces/parked/T558i-round2/new-files.tar` in the root. Then:

1. **`compiler/types/types.ax`**: remove `ClosureCapture.lent`. Keep `source_db`, `once_params`, `unwind_captures`.
2. **`compiler/types/check/exprs.ax`**: keep all hunks except the writes of `lent`: no limit in `record_cap`, `cap_bytes` from `vars_len`, `HIR_EXPR_LOOP` in `scan_expr_captures`, `Copy` before `is_moved`, `source_db`, the entry `| 5usize`
   (still needed only if a kept function reads it; else remove), `is_mut` of the captured parameter when the body changes it.
3. **`compiler/traits/solver.ax`**: remove `capture_open_mode` and its two uses. The file is then as at HEAD. An owned capture is no `Fn` or `FnMut`, as at HEAD.
4. **`compiler/own/unsafe.ax`**:
   - Remove `DECIDE_*`, `DecideRun`, `capture_total`, `capture_step`, `capture_settle`, `stay_function_of`, `stay_closure`, `stay_next_closure`, `stay_in_function`, `stay_in_body`, `stay_in_mir`, `stay_store_ok`, `stay_place_holds`,
     `stay_operand_holds`, `stay_rvalue_ok`, `stay_term_ok`, `stay_call_ok`, `stay_params_in`, `stay_views_ok`, `stay_views_ok_in`, `stay_bind_calls`, and any helper that then has no caller.
   - `own_decide_captures(env)` is one pass over the closure types, inner ones first (the loop of `capture_pass`; an instance copies the modes of the closure as written with `capture_copy_modes`): for each closure `capture_decide`.
   - `capture_decide`: without `lent`, `guessed` and `trial`. A capture with `CAP_MOVE` is skipped. A non-`Copy` capture by view or copy opens `capture_walk`, unchanged.
   - `capture_set` may only write `CAP_MOVE`, or `CAP_VIEW` for a `CAP_COPY` capture that is not `Copy`; anything else is an internal error. This check stays in the product: it is the rule of ADR-0070.
   - Keep `once_check_use`, `once_bound_lost`, `once_report`, `own_param_called_once` and `capture_callable`. They ask "does this type hold a closure that owns a capture" with `StayCtx` (`owners`), `stay_holds`, `stay_search`, `stay_search_list`: rename these to
     `holds_*` and drop the fields that have no reader. `once_bound_lost` marked a capture with `lent` for "how did typeck answer": typeck now answers `false` for a guessed `CAP_MOVE`, so the question is needed only for a capture that `capture_walk` raised.
     Keep that fact in a `PtrU32Map` of raised closures, or ask the bound again with the mode set back during the question; do not bring a field for it back into `ClosureCapture`.
5. **`compiler/own/init.ax`, `compiler/lir/builder.ax`**: as in the patch (call uses up the closure, `own_capture_moves`, no 64 limits, messages, `--panic unwind` refusal).
6. **`compiler/mir/drop.ax`** (finding E, ADR-0070 D2): `mir_type_needs_drop_cached` keeps its answer by type (`DropNeedsCache.states`). `capture_walk` builds MIR of closure bodies, so an answer "no drop" for an inner or neighbour closure can be stored before its mode
   becomes `CAP_MOVE`. Add `pub fn drop_needs_cache_reset(thir)` that zeroes `states` (not `copy_states`), and call it in `capture_set` whenever a mode changes. Then search `compiler/` for every other cache by `TypeId` or closure that reads a capture mode, directly or through
   `type_copy_facts` / `type_is_copy` / layout, and list each in the report with "cleared here" or "filled only after the decision".
7. **`compiler/mir/async_lower.ax`**: as in the patch (a called closure is not dropped again after an await).
8. **Message** (`own_report_once`, `own_once_help`). When the closure owns the variable and its body assigns to it (the captured parameter is `is_mut`), the help is:
   ``to call it more than once, move the value into a local first: `let old = w;` and then `w = ..old..` ``. Otherwise as in the patch (`view(w)`, `w.clone()`). The text for `--panic unwind` stays. The same help for a refused `FnMut` bound (`once_report`).
   When typeck itself refuses the bound (HEAD: `the trait bound is not satisfied`), add the help there if it is a small change; else leave it for T558r and say so.

## Tests
- All files of `new-files.tar` stay, **except eight that need T558r** because HEAD refuses them (checked 2026-12-26): `tests/run/closure_capture/` `refill_arg`, `refill_fn_mut`, `refill_fn_mut_send`, `refill_in_thread`, `refill_paths`, `refill_stays`, `qa_fn_mut_refill`, `unwind_first_abort`.
  Do not put them into the tree; T558r takes them from the tar. If another run test fails *only* because an owned refilling closure is called twice or used as `FnMut`, treat it the same and list it in the report and in T558r. A wrong drop is never a reason to move a test.
- New `run/closure_capture/refill_local.ax`: `let old = w; w = step(old);` in a closure that is called three times, passed to an `F: FnMut<i32>` function, and called in a closure; `w` read afterwards. And `w = w.next()` the same way. New `unwind_first_abort` variant with this body under `--panic abort`.
- New `ui/closure_capture/refill_owned_err.ax`: `w = step(w)` and `drop(w); w = new`, called twice and passed as `FnMut`: code, place, and the help text of point 8. Follow the help literally in a run test: it must compile.
- The five tests of the last check must pass as they are: `qa_drop_starts_thread`, `qa_async_one_way`, `qa_async_not_called`, `qa_async_beside`, `ui/qa_guard_calls_moved_err`. All spellings of findings A, B, C, D as programs that HEAD accepts must give the output of HEAD.
- Comments at the top of tests that speak of "holds a view" / "stays in its frame" are corrected.

## Acceptance
- [ ] `tests/ui/closure_capture`: one error test for each form that moves a captured value, with exact code and place, and a valid counterpart. `tests/run/closure_capture`: drop counts (interp, native, native-O1).
- [ ] **No regression by construction:** for a set of at least 300 programs (`fuzz.py`, `fuzz_esc.py` in the parked folder, with guards that have a `Drop`, and `async fn`, added to `fuzz_esc.py`; set `AXC` and the path of the HEAD compiler), every program that HEAD accepts and runs right in the three modes is accepted
      with the same output, except bodies under `--panic unwind` that can panic between the move and the refill. Every program refused now and accepted at HEAD drops wrongly at HEAD.
- [ ] A search in the change set for writes of `ClosureCapture.mode` shows that none turns `CAP_MOVE` into something else; the report lists the places.
- [ ] `check`, `run` and `build` agree. std, the examples and the compiler still build; every place that had to change is listed in the report.
- [ ] `FIXED-POINT (O1) OK`; memgate PASS; the task gate passes; report `_workspaces/reports/T558i-report.md` gets a section "Round 3 (ADR-0070)" with exact `## Files changed`.

## Out of scope
- Calling a closure with `w = step(w)` more than once (T558r). Views that reach a thread (T558m). A `Drop` that reads a view (T558q). `w = step(old)` under `--panic unwind` (T558o).
- Moves out of views (T588-T590), new closure syntax, `docs/`, `bootstrap/axiom0/`.

## Log
- 2026-12-24 created by orchestrator (T558a-qa round 1; reproduced on HEAD)
- 2026-12-24 architect (unblock-T558a cycle 2): order: after T558a, before T599 (same files). T558a decides captures with `tc_is_copy_here`; a captured bare `T: Copy` is moved until T599, as at HEAD, so no test here may need it twice

- 2026-12-24 (T558a check, round 3): more urgent since T558a. `let c = || { x = b; }; c(); eat(x);` with `b` of a type `W<R>` leaked before and now drops `b` twice; plain structs already do so. Add the case `x = b` in a closure body to the tests.
- 2026-12-24 21:16:17 started (attempt 1) T558i-impl
- 2026-12-24 orchestrator: compiler/mir/async_lower.ax added to paths (a called closure is dropped again after an await)
- 2026-12-25 orchestrator: fix round 1: compiler/lir/builder.ax added (64-capture limit in the closure call). Panic between move and refill of a capture: prefer a hidden drop flag, refusal only as a reported fallback
- 2026-12-26 03:45:57 block: QA round 2 FAIL (3rd): D a Drop impl that starts its closure in a thread gets a view (use after the frame, regression); E async fn that does not call a kept closure never drops the capture (regression, DropNeedsCache); F value given away while a guard calls the closure in its Drop. Change set in _workspaces/parked/T558i-round2
- 2026-12-26 03:52:22 unblocked (cycle 1) 
- 2026-12-26 architect (unblock-T558i, ADR-0070): rescoped to the safety part (modes are only raised); refilling closures with more than one call move to T558r, the drop that reads a view to T558q; depends += T799p, paths += compiler/mir/drop.ax
- 2026-12-26 11:29:23 started (attempt 1) T558i-impl
- 2026-12-26 12:38:58 accepted by QA -> done
