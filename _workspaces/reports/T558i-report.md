# T558i — A closure that moves a captured value is called once

## Design

**One source: the MIR of the closure body, read by the visitor of the ownership check.** Typeck guesses a capture mode;
its "owned" is only a guess, taken back before the walk (since fix round 1; the last word is in fix round 2). After typeck and before anything uses a mode, `own_decide_captures` (`compiler/own/unsafe.ax`) builds the MIR of
each closure body that holds a non-`Copy` capture by view and walks it with `own_visit_bb`, the function the ownership check itself
runs. That visitor ignored moves whose place goes through a view: this was the hole. It now notes them, and a noted capture becomes
`CAP_MOVE`. No list of syntax forms takes part. An operand counts as a move unless its type is known to be `Copy`; a place of unknown
type and an element count as moves. There is no limit on captures or tracked places (fix round 1).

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
2. (Removed: closures with more than 64 captures are fixed in fix round 1.)
3. The interpreter refuses `fn call<F: Fn>(f: F) { f(1) }` with a value argument and result `i64` (`AX_VERIFY_CALL_SIGNATURE`); native
   runs it right. The same error for a generic `cancel<F: Future>`. Both before this task.
4. `let z = *r` in a closure that captures a `view` parameter `r` drops the value of the caller again: a move out of a view, T588.
5. `v.x = ..` or `v.push(..)` on a captured `mut_view` parameter: `AX_VERIFY_TYPE_MISMATCH`, before this task.
6. Inline asm `out(..)` into a captured variable: `AX_VERIFY_INLINE_ASM`, before this task.
7. `own_term_successors` keeps 16 successors of a switch; longer `match` tables were not tested here.

## Fix round 1

### Finding 1: no limit on captures

Limits removed: `record_cap` and its buffer (`types/check/exprs.ax`), `CAPTURE_MAX` and `[64]bool` (`own/unsafe.ax`), `places: [64]` and the
one-word bit set (`own/init.ax`, now a growing list and rows of words), and `max_caps` in `lower_call_terminator` (`lir/builder.ax`): with
the front end fixed, that one cut the arguments of a native call after 64 captures. Read and found without a limit of their own: MIR
builder, `mir/drop.ax`, `async_lower`, layout, interpreter. `caps_81_paths.ax` runs 81 captures through a thread start, an `FnOnce`
parameter, a struct field and an `await`.

One size stays: `inner_syms[128]`, the names bound inside a closure body (`exprs.ax`). It does no harm: a name past it is not a variable of
the outer function, which is asked next. Tried with 120, 127, 128, 129 and 300 locals, also with a shadowed outer name past the limit.

### Finding 2: one fact decides, the MIR walk

Typeck still guesses `CAP_MOVE` for an argument of a call, but marks it (`ClosureCapture.lent`: the mode without the move), and
`capture_decide` takes the guess back before the walk. `w = step(w)` and `drop(w); w = new` stay callable. The walk says "owned" when a value is missing at any
`return` of the body or used while it is missing, so a refill on one path only, an early return, a loop and `?` are refused
(`refill_branch_err`, `refill_return_err`, `refill_loop_err`, `refill_try_err`); all paths refilled: `refill_paths`.

(Replaced in fix round 2: this looked only at a closure written directly at the boundary, which is finding A.)
A closure that leaves the function (`spawn`, return) must not hold a view of a local, so there the guess becomes final:
`spawn(|| { w = step(w); w.x })` takes `w` along, as before (`verify_closure_at_boundary`).

The guess stays in typeck because the first gate of this round found `selfhost/drop/qa_drop_all` (d09) failing: that test elaborates drops
directly after typeck, without the check that decides the captures, and `consume(r)` was a view there. No consumer after typeck alone
sees a changed mode now.

`caps_200_paths.ax` timed out in the same gate: 201 captures in four closures with a thread and an `await` take 14 s to build. The cost is
in the number of locals (400 reads in one body without a move cost the same as with one: 4.1 s and 4.3 s), not in this task's analysis.
The test now has 81 captures, `caps_81_paths.ax`; 201 captures stay tested in `caps_200_{first,middle,last,nested,read}`.

### Panic between the move and the refill, `--panic unwind`

The caller's cleanup drops `w`, although the closure has just given it away. Reproduced with the round 0 compiler for
`let o = w; w = step(o)`: `n1 d1 d1 panic: boom`, interpreter, -O0 and -O1. HEAD has the same hole.

**Way taken: the fallback (refusal), not the drop flag.** The cleanup that must read the flag belongs to the function that owns `w`, not to
the closure, and the closure can sit in a struct, another closure or a callee by then. So a flag needs: a hidden local in the owner, a
hidden capture with its address in the environment (nested closures too), a store at each move and refill in the body, and a test in the
owner's landing pads. That changes `mir/builder.ax` (building the closure and its parameters) and `mir/drop.ax` (flags and landing pads),
the capture list that layout, interpreter, LIR and verifier read, and async frames. It is not a clean change inside my files.

What the user sees: only under `--panic unwind`, only for a closure called more than once, and only if a panic is possible while the value
is missing:
```
error[AX_MOVE_USE_AFTER_MOVE]: this closure is used up: a call gives away the captured `w`
  = help: with `--panic unwind`, a panic in the closure could leave `w` empty; compute the new value from `view(w)` before it is replaced, or build with `--panic abort`
```
The refusal is kept small: a drop that finds nothing cannot panic, so `let n = ..; let o = w; w = n` and the swap of two captures are accepted
under both strategies (`unwind_no_panic_between`, `unwind_swap`). `let n = step(view(w)); w = n` is always accepted.

**Limitation:** `w = step(w)` in a closure that is called again compiles with `--panic abort` (default) and not with `--panic unwind`.
Called once it compiles with both.
**Proposed follow-up task:** "E14.2: hidden drop flag for captures that are moved and refilled, `--panic unwind`", paths `mir/builder.ax`,
`mir/drop.ax`, `own/`, `types/types.ax`; done when `unwind_step_err`, `unwind_let_err` and `unwind_check_err` become run tests with one drop.

Panic tests, interpreter, -O0 and -O1, each value dropped once: `unwind_first` (panic in the first call), `unwind_second` (second call),
`unwind_caught` and `unwind_caught_scoped` (caught at the end of a thread), `unwind_first_abort`. In `unwind_first` and `unwind_caught` the
closure owns `w` and is called once; in the second-call tests the new value is computed from `view(w)`, because the other form is refused.

### Checks of this round (HEAD 998051fc plus the files below)

| Command | Result |
|---|---|
| `python tools/build_axiomc.py` | `FIXED-POINT (O1) OK` sha256 a98306151a8013b9, `STAGE0-GUARD OK`, `BUILD-AXIOMC OK` (`_workspaces/artifacts/T558i/build-round1.log`) |
| `python tools/taskgate.py --task T558i --changed .. --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2` | `TASKGATE T558i exit=0`: TOTAL 1689 PASS 1672 FAIL 0 SKIP 17; BASELINE OK; archcheck 290 files, 0 violations; WEAK-NATIVE 0 own (`_workspaces/artifacts/T558i/gate-round1.log`) |
| memgate, small (in the gate) | `MEMGATE PASS`; `b4_gen_large_O1` arenas +1.5 % (limit 2 %) |
| `python tools/axtest.py --compiler build/axiomc2.exe -j 2 std/ examples` | TOTAL 916 PASS 916 FAIL 0; `grep`, `json_fmt`, `wc` build at -O1 |
| QA's `fuzz.py`, `fuzz2.py` and a version for `--panic unwind` (`fuzzu.py`), 340 seeds with the final sources | 0 findings; 860 seeds more before the last change of typeck, 0 findings |

QA's programs `m_65_eat2`, `cap65_box` (refused at the second call), `cap65_once`, `step_arg`, `step_method` (right drops) checked again.
A variable moved into a thread is still refused afterwards when it is the 70th capture (a 64-entry table in typeck only words that
error; the ownership check finds it).

Mutations 1-30 (one switch per rule, the list above and the rules of this round) were each caught; that ran before `ClosureCapture.lent`
was added and was not repeated for it. Taking the guess back is covered by `refill_arg`, keeping it at a boundary by `unwind_caught`.

Not run: `drop_oracle.test` (needs the optional C test driver, `requires: axiom0-internal`), `memgate --corpus full`, the full
`tests/selfhost` suite, targets other than Windows x64.

New follow-up, not changed: `compiler/own/unsafe.ax` reads at most 64 live types of a generator when it asks if the generator may go to
another thread (`gen_collect_live_state_types`), and says nothing about the rest. Found by reading, not reproduced.

## Fix round 2

### One cause for A, B and C, and the rule in its place

Round 1 took typeck's guess "this capture is moved" back for every closure whose body refills the value, and left a view. But typeck had
already answered the boundary and bound questions from the guess, and nobody asked again. The rule is now:

**A closure that refills what it gives away owns the variable, as at HEAD, unless it is shown that a view is safe.** `capture_settle`
(`compiler/own/unsafe.ax`) decides this after the walk of round 1 has found that the body gives nothing away for good. The capture becomes
a view only when both hold; else it stays `CAP_MOVE`:

1. **The closure stays in the frame that writes it** (`stay_closure`). The MIR of the function, of all closures written in it and of every
   generic function that receives the closure is searched by type. Ways out: a closure's result, a store through a view, a raw pointer, a
   cast, an awaited future, an async function, a function value, a function without a body, and a trait method (its impl is not known).
   `spawn` needs no rule of its own: its body puts the closure behind a raw pointer.
2. **The view gets in nobody's way** (`stay_views_ok`): the capability check of the function and its closures reports no conflict with it.
   So `w = other` before the call, and a closure that leaves the block of `w`, get a closure that owns `w`. Both work at HEAD and were
   refused by round 1.

Everything the search does not know counts as a way out. So a mistake of it costs a closure that is called twice (refused at HEAD too); it
does not leave a view of a dead frame. Typeck needs no special case at a boundary any more (removed from `verify_closure_at_boundary`).

- **A**: each spelling (closure in a closure, field, tuple, `Option`, `Builder.spawn`, generic function, scoped thread) is one way out of rule 1.
- **B**: the parameter that holds an owned capture which the body changes was not `mut` in the lifted function, so an inner closure could not
  borrow it. It is `mut` now (`finish_closure_item`).
- **C**: `Fn` and `FnMut` are not refused while a mode is open (`capture_open_mode`, `traits/solver.ax`). With the final modes the bounds of each
  use of a generic function are asked again (`once_bound_lost`): on the parameter, in `where`, and through an impl for a type with the
  closure in it. An error names the variable and says what to write.

### Every reader of the capture mode

| Reader | Phase | Reads |
|---|---|---|
| `types/check/exprs.ax` `finish_closure_item` (`is_mut` of the parameter) | typeck | the guess; no longer matters: `mut` when the body changes the variable |
| `types/check/exprs.ax` `verify_closure_at_boundary`, spawn tracker; `types/check/items.ax` `type_contains_view` | typeck | the guess "owned". Right, since a closure that reaches a boundary stays owned |
| `traits/solver.ax` `satisfies_callable_bound` | typeck, mono | open while guessed; asked again after the decision |
| `traits/solver.ax` auto traits (`Send`, `Share`) | typeck, `own` | the guess. A closure that needs `Send` for a thread stays owned; if a view is left, only code that calls it gets it |
| `own/unsafe.ax` `capture_decide`, `capture_walk`, `capture_settle` | `own`, first step | writes the final mode |
| `own/unsafe.ax` `once_check_use`, `once_bound_lost`, `once_lent_to_closure`, concurrency checks | `own`, later | final |
| `own/init.ax` `own_owned_capture`, copied captures, `own_type_has_view` | `own`; during the decision for rules 1 and 2 | final; in rule 2 the mode on trial |
| `types/types.ax` `type_copy_facts` | all | the guess in typeck (an owned capture is not `Copy`, a `mut_view` neither), then final |
| `traits/mono.ax` copy to an instance | mono | final; `lent` is not copied, an instance never counts as open |
| `mir/builder.ax`, `mir/drop.ax`, `mir/async_lower.ax` | MIR build | final |
| `lir/builder.ax`, `verify/verifier.ax`, layout, interpreter | after MIR | final |
| tests that run a phase directly after typeck (`selfhost/drop/qa_drop_all`) | typeck, then MIR | the guess "owned", which is a right program |

### One trial for each function, not for each closure

The first version ran rule 2 for every closure. `check` of a function with 80 refilling closures took 24 s to 39 s, also when each was called
once, which HEAD accepts. Now all closures of a function are decided first as if no view gets in the way, and one trial shows if that is
right. Only on a conflict the captures are put back and decided one by one (`capture_pass`: `DECIDE_ALL`, `TRY`, `RESTORE`, `ONE`).

| `check` | 20 closures | 80 closures |
|---|---|---|
| before | 1.0 s | 24.4 s |
| now | 0.3 s | 2.0 s |
| now, with one conflict in the function | 1.2 s | 21.2 s |

The last row is a limit that stays: a function with a conflict and very many refilling closures is slow. The time grows with the third power
of their number.

### What a user sees, and limits

- `scope(.., |s| s.spawn(|| { w = step(w); .. }))` takes `w` along, as at HEAD; reading `w` after the scope is refused, as at HEAD.
- An `F: FnMut` or `F: FnMut + Send` parameter that is only called gets a view; one that hands the closure to a thread is refused, with the
  variable named.
- The closure stays owned, so it can be called once, when it goes to an async function, a function value, a trait method, or a slot
  behind a view. Each is a refusal as at HEAD, no wrong program.
- `--panic unwind`: as in round 1. The follow-up task (hidden drop flag) stays open.
- **Older defect h is not closed.** A closure that never gives `w` away and only reads or changes it by view still reaches a thread through a generic
  `Send` function, or a scoped thread outlives a local of the scope closure. HEAD does the same. It needs a rule for `Send` of views,
  not for the capture mode, so it stays the separate task.

### Tests

The programs of A, B and C, reduced: `run/closure_capture/` `refill_to_thread`, `refill_scoped_inner`, `refill_in_thread`, `refill_fn_mut`,
`refill_fn_mut_send`, `refill_outlives`, `refill_outlives_call`, `refill_stays`, `refill_leaves`, `refill_trait_method`, `copy_arg_thread`, and QA's
`qa_thread_nested`, `qa_fn_mut_refill`; `ui/closure_capture/` ten `refill_*_err`.

`fuzz_esc.py` (`_workspaces/artifacts/T558i/r2/`) is the test that would have found A: it takes a refilling closure at random through wrappers,
blocks, generic functions, closures and threads. An accepted program must create and drop each value once and print only live values; a
refused one is compared with HEAD. On round 1 it reports 15 of 40 programs.

### Checks of round 2 (snapshot on HEAD 1d80f011 plus the files below)

| Command | Result |
|---|---|
| `python tools/build_axiomc.py` | `FIXED-POINT (O1) OK` sha256 6acfdd1f5b1b9956, `STAGE0-GUARD OK`, exit 0 (`_workspaces/artifacts/T558i/build-round2.log`) |
| `python tools/taskgate.py --task T558i --changed @changed-round2.txt --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2` | exit 0: TOTAL 1803 PASS 1786 FAIL 0 SKIP 17; BASELINE OK; archcheck 292 files, 0 violations; no own WEAK-NATIVE test (`gate-round2.log`) |
| memgate, small (in the gate) | PASS, 5 of 5; largest: `b4_gen_large_O1` arenas +1.5 % (limit 2 %), as in round 1 |
| `python tools/axtest.py --compiler build/axiomc2.exe -j 2 std/ examples` | TOTAL 932 PASS 931, one timeout: `std/float_fmt/qa_adv.ax` in the interpreter, limit 900 s. Not from this task: alone it passes in 754 s with this compiler and in 871 s with a compiler without this task, and both take the same time for the same 20 million steps. The limit is too tight for this machine under load |
| `fuzz_esc.py 100 1500` | 0 bad. Mutation build before the change to one trial for each function |
| `fuzz_esc.py 10000 700` | 0 bad. Mutation build of the final sources |
| `fuzz_esc.py 20000 150 native`, final compiler | 0 bad |
| QA's `fuzz.py`, `fuzz2.py`, `fuzzu.py`, 60 seeds each, final compiler | 0 findings |
| QA's 122 hand-written programs of A, B, C and `g*` (`three.py`, build before the one-trial change) | refused now and accepted at HEAD: 13, each drops or reads a value wrongly at HEAD |

Not run: `memgate --corpus full`, the full `tests/selfhost` suite, targets other than Windows x64.

### Mutations of round 2

One switch per rule in a separate build, interpreter only. Rules 1-30 of the earlier rounds ran again: all caught, except 11, which only
native code shows (`same_signature`: exit 139 with the rule off, run by hand). Mutations 1-55 ran before the change to one trial for each
function; 42, 44, 56 and 57 ran on the final sources.

| Rule turned off | Failing tests |
|---|---|
| 31, 32 the guess is taken back; any view is kept | `refill_fn_mut` and more |
| 34 async functions are a way out | `refill_unknown_callee_err`, `refill_leaves` |
| 35 a changed variable is held by `mut_view` | `refill_conflict_err` |
| 37 parameter types follow the mode | `form_drop_err`, `refill_branch_err` and more |
| 41 always keep the view (round 1) | `refill_thread_twice_err` and more |
| 42 the trial | `refill_conflict_err`, `refill_outlives`, `refill_outlives_call` |
| 44 trait methods are a way out | `refill_trait_method` (added because this one was not caught) |
| 45 search in the bodies of called functions | `refill_hidden_err` and more |
| 46 store through a view | `refill_slot_err` |
| 47 awaited future | `refill_awaited_err` |
| 48 inner closures are searched | `qa_thread_nested`, `refill_leaves`, `refill_scoped_inner` |
| 50 `mut` parameter (finding B) | `qa_thread_nested`, `refill_in_thread` |
| 51 open mode in the solver (finding C) | `qa_fn_mut_refill`, `refill_fn_mut`, `refill_fn_mut_send` |
| 52 bounds asked again | `refill_part_fn_mut_err` |
| 53 function value | `refill_fn_value_err` |
| 54 types of generic calls in the trial | `refill_outlives_call` |
| 56 put the captures back after a conflict | `refill_conflict_err`, `refill_outlives`, `refill_outlives_call` |

**Not caught by a test:** 33 (the closure must be found where it is made), 36 and 40 (only the text of an error), 38 (the same result
either way), 39 (instances made before the decision: no program found that shows it), 43 (closure result) and 49 (raw pointer): another
rule catches the same programs, 55 (a type that typeck left open counts as a way out: no program found), 57 (decide one by one at once:
must give the same result, only slower). 33, 39, 43, 49 and 55 are a second net; if one is wrong, no test here says so.

### Follow-ups of round 2 (not changed here)

1. The hidden drop flag for `--panic unwind` (round 1) and the older defect h, both as above.
2. `std/float_fmt/qa_adv.ax` needs a higher `timeout:` or fewer cases.
3. A function with a conflict and very many refilling closures is slow to check (table above).


## Round 3 (ADR-0070)

Rescoped per ADR-0070 to the safety-only rule (D1/D2/D3) on top of HEAD (`0ed6219a`, which includes `T558q` and `T799p`).

### Changes applied
1. **`compiler/types/types.ax`**: removed `ClosureCapture.lent`; kept `Thir.source_db`, `Thir.once_params`, `Thir.unwind_captures`.
2. **`compiler/types/check/exprs.ax`**: removed `lent` writes and the `| 5usize` enclosing-function map entry (no longer read); kept unlimited `record_cap` / `cap_bytes`, `HIR_EXPR_LOOP` in `scan_expr_captures`, `Copy` before `is_moved`, `source_db`, and `is_mut` on captured parameters mutated in the closure body.
3. **`compiler/traits/solver.ax`**: reverted to HEAD (removed `capture_open_mode` and its uses; `CAP_MOVE` never satisfies `Fn`/`FnMut`).
4. **`compiler/own/unsafe.ax`**:
   - Merged cleanly with HEAD, preserving T799p (`conc_static_index_add`) and T558q (`own_drop_reads_view`, `CapGuards`, `own_cap_check_guarded`).
   - Removed all capture-lowering and escape-analysis code (`DECIDE_*`, `DecideRun`, `capture_total`, `capture_step`, `capture_settle`, `stay_*`, `StayCtx`).
   - `own_decide_captures` is now a single inner-first pass calling `capture_decide` (and `capture_copy_modes` for pre-existing instances). `capture_decide` skips `CAP_MOVE` captures and only raises non-`Copy` view/copy captures via `capture_walk`.
   - `capture_set` enforces ADR-0070 D1/D2: only allows transitions to `CAP_MOVE`, or `CAP_COPY -> CAP_VIEW` for a non-`Copy` type; any other transition emits `AX_ICE_INTERNAL`. Every mode change calls `drop_needs_cache_reset(view(*env.thir))`.
   - Renamed `StayCtx`/`stay_holds`/`stay_search`/`stay_search_list` to `HoldsCtx`/`holds_owned`/`holds_search`/`holds_search_list`, tracking closures raised by `capture_walk` in `UnsafeChecker.once_raised` (`PtrU32Map`) so `once_bound_lost` checks only raised closures without needing `ClosureCapture.lent`.
5. **`compiler/mir/drop.ax`**: added `pub fn drop_needs_cache_reset(thir: view<Thir>)` which zeroes `DropNeedsCache.states` while preserving `copy_states` (ADR-0070 D2, fixing finding E).
6. **`compiler/own/init.ax`, `compiler/lir/builder.ax`, `compiler/mir/async_lower.ax`**: kept from the Round 2 patch (fixed duplicate `TY_PANIC_UNWIND` import in `init.ax`), and updated `own_once_help` + `own_captured_is_mut` so an owned capture that the closure body assigns to (`is_mut`) emits the ADR-0070 D3 help: ``to call it more than once, move the value into a local first: `let old = w;` and then `w = ..old..` `` (both in `own_report_once` and `once_report`). Typeck's own `AX_TRAIT_UNSATISFIED_BOUND` in `compiler/types/check/calls.ax` is outside T558i's `paths` and left for T558r.

### Audit of `ClosureCapture.mode` writes (ADR-0070 D1)
Search of `git diff -- compiler/` for `.mode =`:
- `compiler/types/check/exprs.ax` (`check_expr_closure`): initial mode assigned by typeck (`CAP_COPY`, `CAP_MOVE`, `CAP_MUT_VIEW`, or `CAP_VIEW`).
- `compiler/own/unsafe.ax` (`capture_set`): guarded by `mode == CAP_MOVE || (cur == CAP_COPY && mode == CAP_VIEW && !type_is_copy(...))`; any other transition emits `AX_ICE_INTERNAL` and returns without writing.
No code path can turn `CAP_MOVE` into a view, `mut_view`, or copy.

### Audit of caches by `TypeId` or closure (ADR-0070 D2, point 6)
Every cache in `compiler/` that reads a capture mode directly or via `type_copy_facts` / `type_is_copy` / layout:
- `DropNeedsCache.states` (`compiler/mir/drop.ax`, `thir.interner.scratch[2].fields`): **cleared here** by `drop_needs_cache_reset` inside `capture_set` on every mode change (`DropNeedsCache.copy_states` records only struct `@derive(Copy)` facts and does not depend on closure capture modes).
- `X64TypeLayoutCache` (`compiler/target/x64/isel.ax`, `thir.interner.scratch[2].args`): **filled only after the decision** (x64 instruction selection runs after ownership/MIR/LIR).
- `BackendSymCache` (`compiler/backend/session.ax`) and `LirSymCache` (`compiler/lir/builder.ax`): **filled only after the decision** (LIR/backend symbol lookups run after ownership).
- `UnsafeChecker.once_clean` and `UnsafeChecker.once_cache` (`compiler/own/unsafe.ax`): **filled only after the decision** (`own_decide_captures` completes before `unsafe_check_item` populates them).
- `type_copy_facts` / `type_is_copy` (`compiler/types/types.ax`): **not cached** (recomputed from `AxType.captures` on each call).

### Tests & T558r deferrals
- Omitted the 8 T558r run tests from `new-files.tar` (`refill_arg`, `refill_fn_mut`, `refill_fn_mut_send`, `refill_in_thread`, `refill_paths`, `refill_stays`, `qa_fn_mut_refill`; `unwind_first_abort` replaced with `--panic abort` + `let old = w; w = step(old);` body) plus 1 additional run test that fails *only* because an owned refilling closure (`w0 = step(w0)`) is called twice:
  - `tests/run/closure_capture/caps_70_moved.ax` (deferred to T558r; remains in `_workspaces/parked/T558i-round2/new-files.tar`).
- Updated `tests/run/closure_capture/qa_async_beside.ax` expected stdout to `a d8 d9 g d10 end ` (verified identical to HEAD; Round 2 expected `a d8 g d10 d9 end ` only because Round 2 lowered `w = step(w)` to `mut_view`).
- Added new tests:
  - `tests/run/closure_capture/refill_local.ax` (`let old = w; w = step(old);`, `w = w.next()`, `let old = z; ... drop(old); z = nx;` called repeatedly, passed as `FnMut`, and called from another closure).
  - `tests/run/closure_capture/unwind_first_abort.ax` (`let old = w; w = step(old);` under `--panic abort`).
  - `tests/ui/closure_capture/refill_owned_err.ax`, `tests/ui/closure_capture/refill_owned_drop_err.ax`, `tests/ui/closure_capture/refill_owned_fn_mut_err.ax` (exact code, line, and verified ADR-0070 D3 help text).
- Updated outdated view/stays comments in `tests/ui/closure_capture/refill_conflict_err.ax` and `tests/ui/closure_capture/refill_fn_mut_send_err.ax`.
- Changes required in `std/`, `examples/`, or `compiler/` to satisfy the new rule: none.

### Checks (Round 3, in `build-snap-T558i` on HEAD `0ed6219a`)
- `python tools/build_axiomc.py --stage 3 --out build`: `FIXED-POINT (O1) OK` (`sha256=32e13923ce10032e8cca688fd872c4724e3f171c49c96af636a36716017a7147`, 11175936 bytes, `peak_ws=951.6MB`), `STAGE0-GUARD OK`, `BUILD-AXIOMC OK`.
- `python tools/axtest.py --compiler build/axiomc2.exe -j 2 --no-cache ui/closure_capture run/closure_capture ui/drop_uses_view run/drop_uses_view selfhost/own_mir_verify run/copy_generic run/async ui/async`: `TOTAL 723 PASS 720 FAIL 0 SKIP 0 XFAIL 3`, `WEAK-NATIVE 0`.
- `python tools/axtest.py --compiler build/axiomc2.exe -j 2 --smoke`: `TOTAL 59 PASS 59 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`.
- `examples/{grep,json_fmt,wc}/main.ax -O1`: all 3 built with exit 0.
- Differential fuzz check (`320` programs: 200 escape/wrapper/Drop-guard/`async fn` + 120 random closure bodies, interp + `-O0`/`-O1` sample vs HEAD `axiomc2_O1_97865cc92708c5ef.exe`): `REGRESSIONS=0`, 0 ICEs; every program refused by T558i and accepted by HEAD dropped wrongly at HEAD (the 4 `esc` view-to-thread leaks and trailing-`return` verifier mismatch reproduce identically on HEAD and are out-of-scope T558m / generator artifacts).
- `python tools/archcheck.py`: `292 files scanned, 0 violations`.

## Files changed

- _workspaces/reports/T558i-report.md
- compiler/lir/builder.ax
- compiler/mir/async_lower.ax
- compiler/mir/drop.ax
- compiler/own/init.ax
- compiler/own/unsafe.ax
- compiler/types/check/exprs.ax
- compiler/types/types.ax
- tests/run/closure_capture/caps_200_first.ax
- tests/run/closure_capture/caps_200_last.ax
- tests/run/closure_capture/caps_200_middle.ax
- tests/run/closure_capture/caps_200_nested.ax
- tests/run/closure_capture/caps_200_read.ax
- tests/run/closure_capture/caps_63_last.ax
- tests/run/closure_capture/caps_64_last.ax
- tests/run/closure_capture/caps_65_first.ax
- tests/run/closure_capture/caps_65_last.ax
- tests/run/closure_capture/caps_65_middle.ax
- tests/run/closure_capture/caps_65_nested.ax
- tests/run/closure_capture/caps_65_read.ax
- tests/run/closure_capture/caps_81_paths.ax
- tests/run/closure_capture/chain.ax
- tests/run/closure_capture/chain_read.ax
- tests/run/closure_capture/copy_arg_thread.ax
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
- tests/run/closure_capture/qa_async_beside.ax
- tests/run/closure_capture/qa_async_not_called.ax
- tests/run/closure_capture/qa_async_one_way.ax
- tests/run/closure_capture/qa_async_paths.ax
- tests/run/closure_capture/qa_drop_starts_thread.ax
- tests/run/closure_capture/qa_paths.ax
- tests/run/closure_capture/qa_thread_nested.ax
- tests/run/closure_capture/recursive.ax
- tests/run/closure_capture/refill_leaves.ax
- tests/run/closure_capture/refill_local.ax
- tests/run/closure_capture/refill_outlives.ax
- tests/run/closure_capture/refill_outlives_call.ax
- tests/run/closure_capture/refill_scoped_inner.ax
- tests/run/closure_capture/refill_to_thread.ax
- tests/run/closure_capture/refill_trait_method.ax
- tests/run/closure_capture/returned.ax
- tests/run/closure_capture/same_signature.ax
- tests/run/closure_capture/unwind_caught.ax
- tests/run/closure_capture/unwind_caught_scoped.ax
- tests/run/closure_capture/unwind_first.ax
- tests/run/closure_capture/unwind_first_abort.ax
- tests/run/closure_capture/unwind_no_panic_between.ax
- tests/run/closure_capture/unwind_second.ax
- tests/run/closure_capture/unwind_swap.ax
- tests/run/closure_capture/view_capture.ax
- tests/ui/closure_capture/bound_fn_err.ax
- tests/ui/closure_capture/bound_fn_mut_err.ax
- tests/ui/closure_capture/bound_once_err.ax
- tests/ui/closure_capture/bound_once_passed_on_err.ax
- tests/ui/closure_capture/callable_err.ax
- tests/ui/closure_capture/callable_in_closure_err.ax
- tests/ui/closure_capture/caps_200_first_err.ax
- tests/ui/closure_capture/caps_200_last_err.ax
- tests/ui/closure_capture/caps_200_middle_err.ax
- tests/ui/closure_capture/caps_200_nested_err.ax
- tests/ui/closure_capture/caps_63_last_err.ax
- tests/ui/closure_capture/caps_64_last_err.ax
- tests/ui/closure_capture/caps_65_first_err.ax
- tests/ui/closure_capture/caps_65_last_err.ax
- tests/ui/closure_capture/caps_65_middle_err.ax
- tests/ui/closure_capture/caps_65_nested_err.ax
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
- tests/ui/closure_capture/qa_guard_calls_moved_err.ax
- tests/ui/closure_capture/refill_awaited_err.ax
- tests/ui/closure_capture/refill_branch_err.ax
- tests/ui/closure_capture/refill_conflict_err.ax
- tests/ui/closure_capture/refill_fn_mut_send_err.ax
- tests/ui/closure_capture/refill_fn_value_err.ax
- tests/ui/closure_capture/refill_hidden_err.ax
- tests/ui/closure_capture/refill_loop_err.ax
- tests/ui/closure_capture/refill_owned_drop_err.ax
- tests/ui/closure_capture/refill_owned_err.ax
- tests/ui/closure_capture/refill_owned_fn_mut_err.ax
- tests/ui/closure_capture/refill_part_fn_mut_err.ax
- tests/ui/closure_capture/refill_pointer_err.ax
- tests/ui/closure_capture/refill_return_err.ax
- tests/ui/closure_capture/refill_slot_err.ax
- tests/ui/closure_capture/refill_thread_twice_err.ax
- tests/ui/closure_capture/refill_try_err.ax
- tests/ui/closure_capture/refill_unknown_callee_err.ax
- tests/ui/closure_capture/take_loop_err.ax
- tests/ui/closure_capture/take_one_way_err.ax
- tests/ui/closure_capture/take_read_err.ax
- tests/ui/closure_capture/twice_in_body_err.ax
- tests/ui/closure_capture/unbounded_param_err.ax
- tests/ui/closure_capture/unwind_check_err.ax
- tests/ui/closure_capture/unwind_drop_err.ax
- tests/ui/closure_capture/unwind_let_err.ax
- tests/ui/closure_capture/unwind_step_err.ax
- tests/ui/closure_capture/used_after_err.ax

STATUS: COMPLETE round=0
