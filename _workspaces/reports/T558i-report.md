# T558i — A closure that moves a captured value is called once

## Design

**One source: the MIR of the closure body, read by the visitor of the ownership check.** Typeck still picks a first capture mode
from the syntax. After typeck and before anything uses a mode, `own_decide_captures` (`compiler/own/unsafe.ax`) builds the MIR of
each closure body that holds a non-`Copy` capture by view and walks it with `own_visit_bb`, the function the ownership check itself
runs. That visitor ignored moves whose place goes through a view: this was the hole. It now notes them, and a noted capture becomes
`CAP_MOVE`. No list of syntax forms takes part. An operand counts as a move unless its type is known to be `Copy`; a place of unknown
type, an element, and anything past the limit of 64 tracked places count as moves.

Not moves, each shown on the MIR:
- the implicit drop directly before the store into the same place (`x = new`);
- a value moved out and stored again on every way to the end of the body, not read in between (`let old = x; x = None; old`), by a
  forward analysis over the blocks. These programs are right today and stay accepted;
- a copy into a temporary of which only the variant, `Copy` parts and read-only views are used (`match mode { .. }`).

**Where the fact is used.** Always through the capture mode:

| Place | What reads it |
|---|---|
| call of a closure, also in a field, an element, a loop | `own_callee_use` (shared by the fast and the exact ownership pass): a closure that owns a capture is used up |
| call through a view | the same function: error, the owner still has the closure |
| closure captured by a closure | the outer body calls it, so the outer closure owns it; inner closures are decided first |
| copying a closure | `type_copy_facts`: a closure that owns a capture is not `Copy` |
| `F: Fn`, `F: FnMut` | `once_check_use`: `AX_TRAIT_UNSATISFIED_BOUND` |
| `F: FnOnce`, `F: Callable` | `own_param_called_once`: the ownership check of the called function, with calls of `F` using it up; also when it passes `F` on or lends it to a closure |
| a closure that calls an outer parameter whose only bound is `FnOnce` | the call is a move of the capture |
| `async fn` | `al_local_init_at`: a called closure that needs drop is no longer saved in the state |

**Message.** `this closure is used up: a call gives away the captured `w``, with the place of the first use, and what to write:
`view(w)`, `w.clone()`, or the closure where it is called. No new syntax, no annotation, no new diagnostic code.

Two more defects of the same class came up and are fixed, because the capture facts are wrong without them:
- `scan_expr_captures` (typeck) did not look into a plain `loop { .. }`: a variable used only there was not captured, and the closure
  read garbage. `break w` and the test `loop_capture.ax` cover it.
- `async fn`: the caller's state saved a closure that a call had used up and dropped it again (`compiler/mir/async_lower.ax`, path
  added by the coordinator).

## Before and after

`head.exe` is the compiler of HEAD without T558a (copied from build-snap-T651b, as the launch prompt allows).

| Compiler | 105 new tests and `run/copy_generic/closure_capture_default_method.ax` (ui by `check`: code and line; run by `run --interp`: stdout) |
|---|---|
| before | 91 of 106 fail: 49 wrong programs accepted, 42 right programs print wrong drops or values |
| after | 0 fail |

The 15 that pass before are the two forms that already worked (`call_arg`, `drop`) and the programs that must stay accepted (reads,
`Copy`, `match` on a payload enum, take and replace, view captures).

Example of the message:
```
error[AX_MOVE_USE_AFTER_MOVE]: this closure is used up: a call gives away the captured `w`
22 |     let b = c();
   |             ^
21 |     let a = c();
   |             - moved here
  = help: to call it more than once, read the value in the closure through `view(w)` or give away `w.clone()`; or write the closure where it is called
```

## `async_lower`: the class

`al_local_init_at` decides if a local still holds a value at an await. Tried with programs, each value dropped once before and after:
an argument moved into a call, a `match` value, `drop(x)`, the return value, the operand of `await`, one field of a struct moved. Only
the called closure (`terminator.func`) was missed; one case covers all its spellings: called before, after and between awaits, in one
branch, in a closure of a closure, through a struct field `(s.f)()`, and a cancelled future (`in_async.ax`, `in_async_cancel.ax`).
No other operand was found missing. `yield` was not tried.

## Checks

Run in `build-snap-T558i` (HEAD bddc2911 and the files below).

| Command | Result |
|---|---|
| `python tools/build_axiomc.py` | `FIXED-POINT (O1) OK` sha256 1aad99dc7793ae8a..., `STAGE0-GUARD OK`, `BUILD-AXIOMC OK` (log `build-final1.log`) |
| `python tools/taskgate.py --task T558i --changed @changed.txt --compiler build/axiomc2.exe -j 2` | `TASKGATE T558i exit=0`: 824 ids, TOTAL 1423 PASS 1419 FAIL 0 SKIP 4 (native after T472); archcheck clean; planned time 15 min, took 27 min |
| memgate, corpus small (in the gate) | PASS, 5 of 5; `b2_json_fmt_O1` arenas -0.5 %, heap +0.8 %, RSS +1.8 %; largest: `b4_gen_large_O1` arenas +1.5 % (limit 2 %). No baseline changed |
| `python tools/axtest.py --compiler build/axiomc2.exe -j 2 std/ run/closure ui/closure run/copy_generic run/async ui/async run/iter examples` | TOTAL 1560 PASS 1557 FAIL 0 XFAIL 3, exit 0 |
| `axiomc2.exe build examples/{grep,json_fmt,wc}/main.ax -O1 --std-root std` | exit 0 for the three |

The first two full builds failed in stage 1: the frozen axiom0 does not type a struct field when the struct is declared after its user.
`CaptureMoves` now stands before `OwnVisitor`.

No file under `std/`, `examples/` or `compiler/` had to change to be accepted by the new rule: the places that had to change are none.

Not run: `memgate --corpus full` (B5/B6; the self-build log shows 942 MB peak working set at -O1, the cap is 1024 MB), the full
`tests/selfhost` suite, other targets than Windows x64. Compile time was not compared with HEAD.

## Mutations

A build with one switch per rule (not in the sources). Each rule off, then the 106 tests as above:

| Rule turned off | Failing tests |
|---|---|
| 1 a move through a view is noted | 89 |
| 2 callee reached through a field or a view | 11, e.g. `field_err`, `element_err` |
| 3 a closure called through a view | `lent_err` |
| 4 `FnOnce`/`Callable` parameter checked in the callee | 6, e.g. `bound_once_err` |
| 5 `Fn`/`FnMut` bound | `bound_fn_err`, `bound_fn_mut_err` |
| 6 drop before a store is no move | `many_take`, `part_refill` |
| 7 a copy that is only read | `many_match` |
| 8 still empty at the end | 86 |
| 9 read while empty | `take_loop_err`, `take_read_err` |
| 10 a store fills the place | `many_take`, `part_refill` |
| 11 own function type for a closure whose modes change | `same_signature` (native and native-O1 crash; the interpreter does not show it) |
| 12 captured `FnOnce` parameter | `param_in_closure`, `param_in_closure_err` |
| 13 parameter passed on | `bound_once_passed_on_err` |
| 14 parameter lent to a closure | `callable_in_closure_err` |
| 15 bare `T: Copy` | `copy_generic/closure_capture_default_method` |
| 16 inner closure changes the mode of the outer one | `chain_err`, `form_nested_capture_err` |
| 17 `loop` is searched for captures | 4, e.g. `loop_capture` |
| 18 async | `in_async`, `in_async_cancel` |
| 19 flow between blocks | 51 |
| 20 an error of the called function is not blamed on the call | `param_in_closure_err` |
| 21 the result of the body leaves it | 42 |

## Behaviour to know

- A closure that calls a captured parameter whose only callable bound is `FnOnce` can be called once, also when the value passed for it
  only reads. `Fn` is what says "often".
- `for x in captured_iterator` uses the iterator up, also for an iterator without `Drop`.

## Follow-ups (not changed here)

1. `check` accepts a call through a trait on `S<closure>` whose method calls the closure twice; `run` and `build` refuse it (they check
   the instance). So for this one shape check and build do not agree. No double drop.
2. A closure with more than 64 captures loses the rest without a message (`record_cap`), before this task as well.
3. The interpreter refuses `fn call<F: Fn>(f: F) { f(1) }` with a value argument and result `i64` (`AX_VERIFY_CALL_SIGNATURE`); native
   runs it right. The same error for a generic `cancel<F: Future>`. Both before this task.
4. `let z = *r` in a closure that captures a `view` parameter `r` drops the value of the caller again: a move out of a view, T588.
5. `v.x = ..` or `v.push(..)` on a captured `mut_view` parameter: `AX_VERIFY_TYPE_MISMATCH`, before this task.
6. Inline asm `out(..)` into a captured variable: `AX_VERIFY_INLINE_ASM`, before this task.
7. `own_term_successors` keeps 16 successors of a switch; longer `match` tables were not tested here.

## Fix round 1

State 09:25: finding 1 (no capture limit), finding 2 (the MIR walk alone decides) and the `--panic unwind` hole are written in the main
tree with their tests. No compiler with them has been built yet: waiting for BUILD-LOCK since 08:25 (T651f, T559a-qa, T799m-qa).

## Files changed

- compiler/mir/async_lower.ax
- compiler/own/init.ax
- compiler/own/unsafe.ax
- compiler/types/check/exprs.ax
- compiler/types/types.ax
- tests/run/closure_capture/chain.ax
- tests/run/closure_capture/chain_read.ax
- tests/run/closure_capture/form_after_return.ax
- tests/run/closure_capture/form_array.ax
- tests/run/closure_capture/form_assign.ax
- tests/run/closure_capture/form_assign_field.ax
- tests/run/closure_capture/form_block.ax
- tests/run/closure_capture/form_branch.ax
- tests/run/closure_capture/form_break.ax
- tests/run/closure_capture/form_call_arg.ax
- tests/run/closure_capture/form_destructure.ax
- tests/run/closure_capture/form_drop.ax
- tests/run/closure_capture/form_enum.ax
- tests/run/closure_capture/form_for_iter.ax
- tests/run/closure_capture/form_if_let.ax
- tests/run/closure_capture/form_if_value.ax
- tests/run/closure_capture/form_let.ax
- tests/run/closure_capture/form_match.ax
- tests/run/closure_capture/form_member.ax
- tests/run/closure_capture/form_member_arg.ax
- tests/run/closure_capture/form_method_arg.ax
- tests/run/closure_capture/form_mut_capture.ax
- tests/run/closure_capture/form_nested.ax
- tests/run/closure_capture/form_nested_capture.ax
- tests/run/closure_capture/form_receiver.ax
- tests/run/closure_capture/form_result.ax
- tests/run/closure_capture/form_return.ax
- tests/run/closure_capture/form_struct.ax
- tests/run/closure_capture/form_try.ax
- tests/run/closure_capture/form_tuple.ax
- tests/run/closure_capture/generic_copy.ax
- tests/run/closure_capture/generic_instances.ax
- tests/run/closure_capture/in_async.ax
- tests/run/closure_capture/in_async_cancel.ax
- tests/run/closure_capture/in_struct.ax
- tests/run/closure_capture/loop_capture.ax
- tests/run/closure_capture/loop_new.ax
- tests/run/closure_capture/many_copy.ax
- tests/run/closure_capture/many_match.ax
- tests/run/closure_capture/many_mut.ax
- tests/run/closure_capture/many_read.ax
- tests/run/closure_capture/many_replace.ax
- tests/run/closure_capture/many_take.ax
- tests/run/closure_capture/moved_into_fn.ax
- tests/run/closure_capture/never_called.ax
- tests/run/closure_capture/one_branch_each.ax
- tests/run/closure_capture/param_in_closure.ax
- tests/run/closure_capture/part.ax
- tests/run/closure_capture/part_refill.ax
- tests/run/closure_capture/recursive.ax
- tests/run/closure_capture/returned.ax
- tests/run/closure_capture/same_signature.ax
- tests/run/closure_capture/view_capture.ax
- tests/ui/closure_capture/bound_fn_err.ax
- tests/ui/closure_capture/bound_fn_mut_err.ax
- tests/ui/closure_capture/bound_once_err.ax
- tests/ui/closure_capture/bound_once_passed_on_err.ax
- tests/ui/closure_capture/callable_err.ax
- tests/ui/closure_capture/callable_in_closure_err.ax
- tests/ui/closure_capture/chain_err.ax
- tests/ui/closure_capture/copied_err.ax
- tests/ui/closure_capture/element_err.ax
- tests/ui/closure_capture/field_err.ax
- tests/ui/closure_capture/form_after_return_err.ax
- tests/ui/closure_capture/form_array_err.ax
- tests/ui/closure_capture/form_assign_err.ax
- tests/ui/closure_capture/form_assign_field_err.ax
- tests/ui/closure_capture/form_block_err.ax
- tests/ui/closure_capture/form_branch_err.ax
- tests/ui/closure_capture/form_break_err.ax
- tests/ui/closure_capture/form_call_arg_err.ax
- tests/ui/closure_capture/form_destructure_err.ax
- tests/ui/closure_capture/form_drop_err.ax
- tests/ui/closure_capture/form_enum_err.ax
- tests/ui/closure_capture/form_for_iter_err.ax
- tests/ui/closure_capture/form_if_let_err.ax
- tests/ui/closure_capture/form_if_value_err.ax
- tests/ui/closure_capture/form_let_err.ax
- tests/ui/closure_capture/form_match_err.ax
- tests/ui/closure_capture/form_member_arg_err.ax
- tests/ui/closure_capture/form_member_err.ax
- tests/ui/closure_capture/form_method_arg_err.ax
- tests/ui/closure_capture/form_mut_capture_err.ax
- tests/ui/closure_capture/form_nested_capture_err.ax
- tests/ui/closure_capture/form_nested_err.ax
- tests/ui/closure_capture/form_receiver_err.ax
- tests/ui/closure_capture/form_result_err.ax
- tests/ui/closure_capture/form_return_err.ax
- tests/ui/closure_capture/form_struct_err.ax
- tests/ui/closure_capture/form_try_err.ax
- tests/ui/closure_capture/form_tuple_err.ax
- tests/ui/closure_capture/generic_err.ax
- tests/ui/closure_capture/in_async_err.ax
- tests/ui/closure_capture/in_loop_err.ax
- tests/ui/closure_capture/lent_err.ax
- tests/ui/closure_capture/method_generic_err.ax
- tests/ui/closure_capture/move_in_loop_err.ax
- tests/ui/closure_capture/param_in_closure_err.ax
- tests/ui/closure_capture/passed_twice_err.ax
- tests/ui/closure_capture/take_loop_err.ax
- tests/ui/closure_capture/take_one_way_err.ax
- tests/ui/closure_capture/take_read_err.ax
- tests/ui/closure_capture/twice_in_body_err.ax
- tests/ui/closure_capture/unbounded_param_err.ax
- tests/ui/closure_capture/used_after_err.ax
- _workspaces/reports/T558i-report.md

STATUS: IN PROGRESS round=1
