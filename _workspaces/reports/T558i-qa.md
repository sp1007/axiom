# T558i QA

## Round 0

Snapshot `build-snap-T558i`, HEAD 975dcb80 (with T799h) plus the change set. Files of the change set are byte-identical to the main tree
(compared one by one); `taskctl changes T558i`: no REFUSED line. The compiler was rebuilt first.

### Verdict in short

The new rule itself is good: 1288 random closure bodies and 1054 random callers against an independent model found no wrong answer. It
fails on one shape in the task's own files: a closure with more than 64 captures (finding 1). Finding 2 is a false refusal with a cause in
the same function; fix it in the same round.

### Finding 1 (blocking) — more than 64 captures: garbage is dropped, on every call, without a message

`compiler/types/check/exprs.ax`, `record_cap`: `if *cap_count < 64 { .. }` has no else. The variables after the 64th are not captured; the
body reads an uninitialised slot. `own_decide_captures` never sees them, so the closure is called as often as wanted. This is follow-up 2
of the report, which says only "loses the rest without a message". It is as old as the limit, but it defeats the rule of this task ("safe
code never drops a value twice through a closure"), and the lost capture is in a path of the task.

Repros in `_workspaces/artifacts/T558i/qa-repro/` (`n<id>` = created, `d<id>` = dropped); `a0..a63` are `i32`, then:

| Program | Body | `check` | Result (interp / -O0 / -O1) |
|---|---|---|---|
| `m_65_eat2.ax` | `s + eat(w)`, `c()` twice, then `w.x` | accepts | `n1 d145 .. d145 .. v1 end d1`: a value that never existed is dropped twice, `w` is still usable |
| `cap65_box.ax` | `let z = w; s` with `w: Box<R>`, `c()` twice | accepts | interp: `AX_UNSAFE_INTERP_UB` misaligned pointer; native: access violation 0xC0000005 in the first call, both levels |
| `cap65_once.ax` | `{ let s = ..; w }`, called once | accepts | returns garbage: `v145 .. d145 d1` |

Expected: every capture is taken (no limit), or a clear error that names the limit. Never silence. Mind `CAPTURE_MAX`, `[64]bool` and
`places: [64]` in `compiler/own/{unsafe,init}.ax` when the limit goes. Add tests: 65 captures with the moved value last, called twice
(error) and once (right drops), and 65 `Copy` captures.

### Finding 2 (to fix in the same round) — `w = step(w)` in a closure is refused, `w = w.step()` is accepted

`step_arg.ax`: `let mut c = || { w = step(w); }; c(); c();` gives `this closure is used up`. The same program with `w = w.step()`,
`h.v = step(h.v)` or `let o = w; w = step(o)` is accepted and drops right (`step_method.ax`). `drop(w); w = new` is refused too, while
`let z = w; w = new` is accepted. Cause: typeck still sets `is_moved` for a path that is a direct argument (`scan_expr_captures`,
HIR_EXPR_CALL), and `own_decide_captures` only raises modes, never lowers them. So the syntax list the task wanted to replace still decides
this form, and "No list of syntax forms takes part" in the report is not true for it. HEAD refuses these as well, so it is no regression
and would not fail the task alone, but it is the obvious spelling (REQ-OWNER-014) and the MIR already gives the right answer.

### The three follow-ups I was asked to judge

- **1** (`check` accepts, `run`/`build` refuse): confirmed with `trait_gen.ax` (`drive<T: Tw>(t: T)` with a closure inside `T`). No program
  gets through to a double drop; all three executions refuse it. Direct trait calls (`s.tw()`) are refused by `check` too. Independent:
  the same split exists at HEAD for a plain use after a move in a trait default method (`self.give(); self.give()`). Separate task.
- **2** (more than 64 captures): defeats the rule, finding 1.
- **6 in the request, 7 in the report** (16 successors of a switch): cannot be reached by a program today. `match` with 24 and 30 arms on
  integers and enums lowers to a chain of two-way switches (MIR dump read). The only wider switch before the ownership check is for
  or-patterns that bind names, and the resolver refuses those (see new defects, d). About twenty programs with the move, the second call or the
  replacement in arm 20 all gave the right answer. The capture analysis itself follows all targets. When or-patterns are repaired,
  `own_term_successors` must be repaired first. Independent.

### Checks

| Command | Result |
|---|---|
| `python tools/build_axiomc.py --out build --stage 3 --opt O1` | `FIXED-POINT (O1) OK` sha256 4b9579b2350a0324, `STAGE0-GUARD OK`, `BUILD-AXIOMC OK` (`qa-build.log`) |
| `python tools/taskgate.py --task T558i --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2` | `TASKGATE T558i exit=0`; 825 ids (own 107, affected 792, smoke 37); `TOTAL 1428 PASS 1422 FAIL 0 SKIP 6 XFAIL 0`; BASELINE OK; archcheck 290 files, 0 violations; WEAK-NATIVE 0 of own; no cache hit used; 23 selfhost ids deferred to the full run (`qa-taskgate.log`) |
| memgate, small (in the gate) | `MEMGATE PASS`; `b4_gen_large_O1` arenas +1.5 % (limit 2 %), `b2_json_fmt_O1` heap +0.8 %, RSS +1.8 % |
| own hand-written programs (about 200, `mkp.py`, `mk2..5.py`) through `check`, `run --interp`, `build -O0`, `build -O1` | only the findings here |
| `fuzz.py` seeds 1000-1899 and 5000-5399 | 1288 programs, 0 findings |
| `fuzz2.py` seeds 100-399 and 5000-5249 | 550 good and 504 bad programs, 0 findings; the one report (seed 122) was a generator slip, checked by hand |

`fuzz.py` makes closure bodies with moves (8 forms), stores, reads, `if`, `match` with guards, `while`, `break`, `continue`, `return` on
`w`, `a`, `h.v`, `h.u`, and keeps its own may-be-empty state. Bodies that end full must be callable 7 times with equal drops in the three
modes; the others must run once and be refused twice. `fuzz2.py` does the same for the callers: closures in variables, structs, tuples,
nested structs and `Option`, passed on, captured again, in sync and `async` functions with awaits anywhere; reading closures stay callable,
also through `F: Fn`. The first seeds of each fuzzer (1000-1899, 100-399) ran with the implementer's build (the same change set without
T799h), the seeds from 5000 with the rebuilt compiler. Bodies that fall under finding 2 are not counted as false refusals.

Mutation: `own_note_capture_move` returns at once (compiler built from the changed bundle): 91 of 107 files of `closure_capture` fail
(ui by `check`: code and line, run by the interpreter); with the real compiler 0 fail. Liveness: a changed `stdout:` in a copy of
`qa_paths.ax` fails in interp, native and native-O1.

Acceptance: forms and counterparts present, exact code and line; drop counts present in three modes; fixed point and gate pass. The goal
"safe code never drops a value twice through a closure" is not met: finding 1.

### New defects, older than this task (same result with the compiler of b002fc69); each needs its own task

- a. **Double drop in safe code, no closure needed:** `async fn t() -> i32 { let c = [mk(1)]; let r = c[0]; let m = ready(1).await; .. }`
  drops the element twice (`A_async_arr_plain.ax`, also `eat(c[0])` and `c[0].u`). A closure in an array has the same fault
  (`a_async_arr.ax`): `al_local_init_at` does not see a move out of an element. Urgent.
- b. A value moved out of an array element leaks the other elements: `let a = [mk(1), mk(2)]; let r = a[0];` never drops 2
  (`A_arr_plain.ax`).
- c. A closure in a trait default method that calls a required method of `self`: `check` passes, interp panics `unresolved function call`,
  build fails with `AX_LINK_UNDEFINED_SYMBOL` (`x5.ax`).
- d. An or-pattern that binds a name is always refused: `AX_NAME_DUPLICATE_BINDING` (`small_or.ax`). `resolve_pat_inner` walks the whole
  list of alternatives with the names of the first one. (Seen with the new compiler; `compiler/resolve` is not in this change set.)
- e. `fn once<F: FnOnce<R>>` declared before `fn often<F: Fn<i32>>` makes `often(|| rd())` an `AX_TYPE_MISMATCH`; swapping the two
  functions cures it (`u1.ax`).
- f. A closure body that ends with `return s;` gives `AX_VERIFY_TYPE_MISMATCH` (`x4.ax`).
- g. `let H { k, .. } = h` with a `Copy` field uses up `h`, `match h { H { k, .. } => .. }` does not; closures follow the same difference.

SPEC-10 says nothing about closures that are called once; the architect should add the rule.

## Files changed

- tests/run/closure_capture/qa_paths.ax
- tests/run/closure_capture/qa_async_paths.ax
- _workspaces/reports/T558i-qa.md

Result of round 0: FAIL.

## Round 1

PAUSED for quota on 2026-12-25; the verdict FAIL already stands because of finding A. "Left to do" is at the end.

Snapshot `build-snap-T558i`, HEAD 1868617a plus the change set; `taskctl changes T558i`: no REFUSED line. Rebuilt first:
`FIXED-POINT (O1) OK` sha256 9ce4aceaa9afabe2, `STAGE0-GUARD OK`, `BUILD-AXIOMC OK` (`_workspaces/artifacts/T558i/qa1-build.log`).
Programs and scripts: `_workspaces/artifacts/T558i/qa1/` (`run.py <files>`, `AXC=<compiler>`). HEAD was compared through `head.exe`, the
compiler of build-snap-T559a (HEAD 998051fc; that task changes only std).

### Finding A (blocking, regression against HEAD): a thread uses a value of a function that has returned

A closure with `w = step(w)` or `drop(w); w = new` that reaches a thread indirectly now holds a view of `w`. HEAD: the closure owns `w`,
each value is dropped once. Now `check` accepts the program and the thread reads and drops dead stack memory.
`g2_thr_step.ax`: `fn t() -> JoinHandle<i32> { let mut w = mk(1); let mut c = || -> i32 { w = step(w); w.x }; spawn(|| -> i32 { c() }) }`

| | interp | -O0 | -O1 |
|---|---|---|---|
| HEAD | `n1 n2 d1 d2 v2` | the same | the same |
| now | `n1 d1 n2 d1 v2` (1 dropped twice, 2 never) | `n1 d1 n65538 d65537 v65538` | `n1 d1 n4 d3 v4` |

(Order of the lines of the two threads and the marker `v192` left out.) The same with:
- the closure in a struct field `g2_fld_step.ax`, a tuple `g8_tup_step.ax`, an `Option` `g8_opt_step.ax`, through `Builder.spawn`
  `g8_bld_step.ax`, through a generic `go<F: FnOnce<i32> + Send>(f)` `g2_gend_step.ax`; each also with `drop(w); w = new` where tried
  (`g2_thr_drop`, `g2_fld_drop`, `g2_gend_drop`);
- a scoped thread started with a local of the closure that `scope` calls: `g6_step_inner.ax`, `g6_drop_inner.ax`, `g6_*_innernest.ax`.

Cause: `verify_closure_at_boundary` (`types/check/exprs.ax`) decides on the guess `CAP_MOVE` and sees no view. It clears `lent` only for
the closure that is itself the argument of `spawn`; for a scoped spawn it keeps `lent`. `capture_decide` then turns the capture into a
view, and nothing asks again. The spelling `let o = w; w = step(o)` is refused in the unscoped forms (`AX_CONC_ESCAPING_VIEW`, SPEC-30
AXS-CONC-023). Direct `spawn(|| ..)`, `spawn(c)` and `spawn(id(|| ..))` are right.
Suggestion: check for views at the boundary after the modes are final (that also closes new defect h), or clear `lent` in every closure
that is reachable from the type at the boundary, and for a scoped spawn when the variable belongs to the scope closure.

### Finding B (regression): correct program refused with an internal error

`g2_in_step.ax`, `g2_in_drop.ax`: `spawn(|| -> i32 { let mut c = || -> i32 { w = step(w); w.x }; c() })` gives
`AX_VERIFY_TYPE_MISMATCH: mutable borrow of immutable local in MIR`. HEAD accepts it, drops right.

### Finding C: round 0 finding 2 is fixed for calls, not for `FnMut`

`twice(|| -> i32 { w = step(w); w.x })` with `fn twice<F: FnMut<i32>>` is refused: `the trait bound is not satisfied`, without help
(`g4_twice_step`, `g4_twice_drop`, `g4_wh_step`, `g4_wh_drop`, `g4_two_ord`). `let o = w; w = step(o)` is accepted (`g4_twice_let`). Cause:
`satisfies_callable_bound` (`compiler/traits/solver.ax`, not in the task's `paths:`) reads the guessed mode during typeck. HEAD refuses it
too. The report's "Typeck's guess is taken back" is not true for this consumer. `twice(|| eat(w))` rightly fails but with the same bare text.

### Round 0 finding 1: fixed

`m_65_eat2`, `cap65_box` refused at the second call; `cap65_once` right. 65, 130 and 200 values moved and refilled (`g7_mv*.ax`): all refilled
is accepted with right drops; first, middle or last not refilled is refused with the right name. `caps_81_paths.ax` loses no coverage: 81 is
above every old limit, and 201 captures through a thread, an `FnOnce` parameter, a field and an `await` (`g7_p_*.ax`) are right in 3 modes.

### Limitation under `--panic unwind`: acceptable for this task

It refuses, it never drops twice; the default is `--panic abort`; the message names the cause and a way out; the flag needs files outside
the task. HEAD refuses the `w = step(w)` form in both strategies, and accepted `let o = w; w = step(o)` only with a double drop. The
follow-up task must be filed. 21 bodies with panics at call 1, 2 or never, sync and async (`gen5.py`, compiler before the rebuild): no
double drop; 18 reports were a slip of my marker text (`Dd1`), checked by eye; the script is corrected.

### Other checks with no finding

- `gen3.py`: about 45 programs: closures nested 2 and 3 deep, branches, match arms and values, loops with `break`/`continue`, fields, swaps,
  generics, trait methods, async, arrays. Right or rightly refused (Box and Vec programs did not compile for reasons of my text: not tested).
- `fuzz.py` seeds 20000-20149 with the rebuilt compiler: 150 programs, 0 findings; refill through a call argument counted as valid.

### Notes, no fault of this task

- `{ let mut w = ..; || { w = step(w); w.x } }` as a block value: HEAD accepts, now `AX_CAP_OUTLIVES_OWNER` (`g1_esc_*.ax`). Safe, and like `w.x = ..` at HEAD.
- New defect h (HEAD has it, urgent, own task): a closure with a view capture passes into a thread through a generic function:
  `fn go<F: FnOnce<i32> + Send>(f: F) -> JoinHandle<i32> { spawn(f) }` with `|| w.x` (`g2_gend_read`, `g2_gend_mut`, `g2_gen_*`), and a scoped
  thread that outlives a local of the scope closure (`g6_let_inner`, `g6_mut_inner`).

### Left to do

1. Task gate: started in the snapshot, runs on in the background; result in `_workspaces/artifacts/T558i/qa1-taskgate.log` (not read to the end).
2. Mutations of the `lent` rules (31-40) and of the old rules: sources and `mutrun.py` in the session scratchpad `T558i-qa/`; the build of
   `mut.exe` was waiting for BUILD-LOCK. No mutation has run yet.
3. `fuzz2.py`, `fuzzu.py` (seeds from 20000) and the corrected `gen5.py`: running, results in `qa1/f2.log`, `f3.log`, `g5b.log`.
4. Snapshot refresh with the two new tests. `qa_thread_nested.ax` passes at HEAD in 3 modes and fails now (findings A, B);
   `qa_fn_mut_refill.ax` fails at HEAD and now (finding C). Its expected output has not been seen from a compiler yet.

## Files changed

- tests/run/closure_capture/qa_thread_nested.ax
- tests/run/closure_capture/qa_fn_mut_refill.ax
- _workspaces/reports/T558i-qa.md

VERDICT: FAIL round=1

## Round 2

Snapshot `build-snap-T558i` on HEAD 48995a38 plus the change set; `taskctl changes T558i`: no REFUSED line. Compiler rebuilt:
`FIXED-POINT (O1) OK` sha256 b123810d70c4ffee, `STAGE0-GUARD OK`, `BUILD-AXIOMC OK` (`_workspaces/artifacts/T558i/qa2/build.log`).
Programs: `_workspaces/artifacts/T558i/qa2/` (`gen_a.py` to `gen_d.py`; `two.py <files>` compares with HEAD, interpreter).
D, E and F were run with this build in interp, -O0 and -O1; HEAD is `r2/headnow.exe`. `check` accepts every program below.

### Finding D (blocking, regression, unsafe): a `Drop` that starts a thread is a way out the search does not know

`stay_term_ok` (`compiler/own/unsafe.ax`) answers `true` for every terminator that is not a call, so `MIR_TERM_DROP` is never followed into the
`Drop` impl. A guard `struct Later<F: FnOnce<i32> + Send> { f: Option<F> }` whose `drop` gives the closure to `spawn` gets a closure with a
view of `w`, and the thread runs after the frame of `w` is gone. No `unsafe` in the program. Test: `qa_drop_starts_thread.ax`.

| | interp | -O0 | -O1 |
|---|---|---|---|
| HEAD | `d1 d2 v2 end` | `d1 d2 v2 end` | `d1 d2 v2 end` |
| now | `d1 d1 v2 end` | `d1 d3 v4 end` | `d1 d3 v4 end` |

The same through a function that builds the guard, with `drop(g)`, and by assigning over the guard (`a_safe_drop_spawn*.ax`,
`d_field_assign_drop.ax`; the interpreter reports a data race for some). This is finding A again by another way.
Suggestion: a drop of a place that holds the closure counts as a way out when a type on the path has a `Drop` impl of its own, or its body is searched.

### Finding E (blocking, regression, wrong result): an owned closure in an `async fn` is never dropped

`async fn u(b: bool) { let mut w = ..; let j = Job { f: || { w = step(w); w.x } }; ready(1).await; if b { show(spawn(j.f)); } }` with `b == false`
never drops `w`. Tests `qa_async_one_way.ax` and `qa_async_not_called.ax`: now `a b ..` in all three modes, HEAD `a d5 b ..` and `a d1 b ..`.
No await is needed (`b_o_late_n.ax`); the sync spelling is right (`b_o_late_s.ax`). A closure beside it is hit as well: `qa_async_beside.ax`
never drops `u` (d10) of a second closure that does not refill anything (HEAD drops twice there, the older async fault this task repairs).
Probable cause, read in the code and not proven by a change: `mir_type_needs_drop_cached` (`compiler/mir/drop.ax`, `DropNeedsCache`) keeps its answer by type for the
whole compile. `stay_*` builds the MIR of the `async fn` while the modes are still on trial, the answer "no drop" for a closure with a view is stored, and
the mode then becomes `CAP_MOVE` without the cache being cleared. Any other cache by type that depends on a capture mode needs the same check.

### Finding F (blocking, unsafe program newly accepted): `w` given away while a guard still calls the closure

`let g = AtEnd { f: Option.Some(|| -> i32 { w = step(w); w.x }) }; drop(w);` where `Drop` of `AtEnd` calls the closure. HEAD: `AX_MOVE_USE_AFTER_MOVE`
at `drop(w)`. Now accepted; `a_once_moved_step.ax` prints `n1 v1 end d1 n2 d1 v2` in all modes: 1 dropped twice, 2 never. Also when `w` is returned
(`a_once_ret_step.ax`). Test: `qa_guard_calls_moved_err.ax`.
The hole under it is older: the checks do not count the drop of a value as a use of the views in it. HEAD accepts the `let o = w; w = step(o)`
spelling and even a plain `struct Vd { v: view<R> }` with a `Drop` that reads `v` (`a_old_view_moved_step.ax`, `a_old_clos_drop_step.ax`: a dropped
value is read). But this task turns a refusal into a double drop. If a drop with an own `Drop` impl counts as a way out (finding D), F closes too.

### Findings A, B, C of round 1: closed

The eleven programs (thread through closure, field, tuple, `Option`, `Builder`, generic function, scope; closure inside a thread; `FnMut` bound)
are right in interp, -O0 and -O1 with this build (`abc.log`; its `BAD` lines are only the place of the main thread's marker `v192`, every drop is right).

### The 13 refused programs

316 programs of round 1 and of the implementer compared with HEAD (with `r2/final.exe`; the 13 again with this build): 13 refused now and accepted at HEAD.
Each one is wrong at HEAD: it drops a value twice (`g3_field_half_err`, `g3_loop_cont_err`, `g4_impl_eat`, `g7_mv{65,130,200}_{first,mid,last}`)
or reads it after its drop (`g6_read_after`). No correct program among them is refused.

### The slow case

Polynomial, not exponential: with one conflict 0.7 s, 1.4 s and 6.8 s for 20, 40 and 80 refilling closures in one function (0.4 s to 0.5 s at HEAD). A real function
has a few such closures. No fault.

### Known points

`w = step(w)` under `--panic unwind`: T558o is on the board. Defect h: T558m is on the board.

### Task gate

`python tools/taskgate.py --task T558i --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2` (`qa2/taskgate.log`): exit 1.
1073 ids (own 176, affected 1043, smoke 37), `TOTAL 1810 PASS 1780 FAIL 13 SKIP 17 XFAIL 0`; archcheck 292 files, 0 violations; `MEMGATE PASS`; WEAK-NATIVE 0 of own.
The 13 failures are the five tests of findings D, E and F and nothing else. `qa_drop_starts_thread.ax` timed out in the interpreter because my
waiting loop was too long; it is shorter now and was run again by hand (table of finding D).

### Not done (quota)

`fuzz.py`, `fuzz2.py`, `fuzzu.py` with this build; `fuzz_esc.py 40000 300` (interpreter) and `41000 40 native` had 0 findings; mutations of round 2 not repeated.
`fuzz_esc.py` has neither guards with `Drop` nor `async`: it cannot find D, E or F and should get both.

### Follow-ups

- New defect, older than this task, needs its own urgent task: the drop of a value with a view in it is no use of that view (finding F, plain struct case).

## Files changed

- tests/run/closure_capture/qa_async_beside.ax
- tests/run/closure_capture/qa_async_not_called.ax
- tests/run/closure_capture/qa_async_one_way.ax
- tests/run/closure_capture/qa_drop_starts_thread.ax
- tests/ui/closure_capture/qa_guard_calls_moved_err.ax
- _workspaces/reports/T558i-qa.md

VERDICT: FAIL round=2

## Round 0 (ADR-0070 rescope)

Snapshot `build-snap-T558i` on HEAD `0ed6219` + T558i's 181 changed files (bundles regenerated; `build/axiomc2.exe` built at `-O1` fixed point: `axiomc2.exe` == `axiomc3.exe` == `axiomc2_O1.exe` == `axiomc3_O1.exe`, `sha256=32E13923CE10032E8CCA688FD872C4724E3F171C49C96AF636A36716017A7147`).

### ADR-0070 acceptance verification

1. **Monotonicity rule (ADR-0070 D1):**
   - `compiler/traits/solver.ax`: identical to HEAD (`capture_open_mode` removed).
   - `compiler/types/types.ax:142-146`: `ClosureCapture.lent` removed.
   - `compiler/own/unsafe.ax`: all lowering and escape-analysis code (`DECIDE_*`, `DecideRun`, `capture_settle`, `stay_*`) removed; `own_decide_captures` is a single inner-first pass calling `capture_decide` (skipping `CAP_MOVE`, raising only via `capture_walk`).
   - `capture_set` (`compiler/own/unsafe.ax:6797-6818`): enforces `mode == CAP_MOVE || (cur == CAP_COPY && mode == CAP_VIEW && !type_is_copy(...))`; any other transition emits `AX_ICE_INTERNAL` (`capture_ice_mode`) and returns without writing.
   - Full grep of `.mode =` across `compiler/`: only initial assignment (`compiler/types/check/exprs.ax:1789,1794,1800`, and boundary raise to `CAP_MOVE` at `:3739`), `capture_set` (`compiler/own/unsafe.ax:6814`), and monomorphization copy (`compiler/traits/mono.ax:744`). No code path turns `CAP_MOVE` into a view, `mut_view`, or copy.
   - Non-blocking style nit: a comment in `compiler/own/unsafe.ax` above `own_decide_captures` still mentions `ClosureCapture.lent`.

2. **Cache invalidation (ADR-0070 D2):**
   - `compiler/mir/drop.ax:568-578`: `drop_needs_cache_reset(thir)` zeroes `DropNeedsCache.states` while preserving `copy_states`.
   - Called on every mode change inside `capture_set` (`compiler/own/unsafe.ax:6816`).
   - Audited all `interner.scratch` and `TypeId`/closure caches across `compiler/`: `DropNeedsCache.states` (cleared here), `X64TypeLayoutCache` (`compiler/target/x64/isel.ax`), `BackendSymCache` (`compiler/backend/session.ax`), `LirSymCache` (`compiler/lir/builder.ax`), `UnsafeChecker.once_clean`/`once_cache` (`compiler/own/unsafe.ax`) are all populated strictly after `own_decide_captures`; `type_copy_facts`/`type_is_copy` are not cached. Matches the table in `T558i-report.md`.

3. **Diagnostic help (ADR-0070 D3):**
   - Verified real `build/axiomc2.exe check --std-root std` output:
     - `tests/ui/closure_capture/refill_owned_err.ax`: `error[AX_MOVE_USE_AFTER_MOVE]` at `20:13`, `= help: to call it more than once, move the value into a local first: `let old = w;` and then `w = ..old..``
     - `tests/ui/closure_capture/refill_owned_drop_err.ax`: `error[AX_MOVE_USE_AFTER_MOVE]` at `18:13`, `= help: to call it more than once, move the value into a local first: `let old = w;` and then `w = ..old..``
     - `tests/ui/closure_capture/refill_owned_fn_mut_err.ax`: `error[AX_TRAIT_UNSATISFIED_BOUND]` at `23:5` and `28:5` (emitted by typeck `compiler/types/check/calls.ax`, outside T558i paths and deferred to T558r per task spec point 8; `once_report` in `compiler/own/unsafe.ax:4751` passes `own_captured_is_mut(t)` to `own_once_help` for raised closures).

4. **Tests & native-evidence spot-proof:**
   - All 172 own tests under `tests/run/closure_capture` and `tests/ui/closure_capture` (including `qa_drop_starts_thread`, `qa_async_one_way`, `qa_async_not_called`, `qa_async_beside`, `ui/qa_guard_calls_moved_err`, `refill_local.ax`, `unwind_first_abort.ax`) PASS with `0 WEAK-NATIVE`.
   - Native mutation spot-proof (in snapshot only, restored afterwards): mutated `d22 d15 d8 ` -> `d22 d15 d999 ` in `tests/run/closure_capture/refill_local.ax`, ran `python tools/axtest.py --compiler build/axiomc2.exe --no-cache run/closure_capture/refill_local.ax` -> `TOTAL 3 PASS 0 FAIL 3` (failed in `interp`, `native`, and `native-O1` at byte 77); restored from main tree and re-ran -> `TOTAL 3 PASS 3 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`.

### Checks

| Command | Result |
|---|---|
| `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T558i` | exit 0, 0 `REFUSED` lines (182 files staged; `qa_fn_mut_refill.ax` deferred to T558r and ignored) |
| `python ../.claude/skills/axiom-tasks/scripts/harness_check.py` (in snapshot) | `HARNESS OK` (exit 0) |
| `python tools/archcheck.py` (in snapshot) | `archcheck: 292 files scanned, 0 violations` (exit 0) |
| `python tools/taskgate.py --task T558i --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --cache-dir "D:\projects\compiler\new lang\_workspaces\artifacts\axtest-cache" --json-out _workspaces/artifacts/taskgate-T558i-qa-r0.json` | `TASKGATE T558i exit=0` (16m59s) |

### Taskgate summary

- Planned: `1039 ids (own 172, affected 1009, smoke 38; deduplicated), 31 under selfhost/` (21 heavy selfhost ids deferred to periodic full run; `unmatched changed files: none`)
- `axtest`: `TOTAL 1730 PASS 1713 FAIL 0 SKIP 17 XFAIL 0` (exit 0)
- `WEAK-NATIVE`: `30 in the run; 0 in the task's own/changed tests`
- `Baseline`: `BASELINE OK`, `Failing ids: none`
- `Cache`: `CACHED 0, miss 583, uncacheable 456, stored 561, dep_source exact, mismatch none`
- `archcheck`: `292 files scanned, 0 violations`
- `smoke-check (tests/smoke.list)`: `OK`
- `memgate` (`tools/memgate.py`, corpus small, milestone M2): `MEMGATE PASS (5 workload(s))` (exit 0, 9.1 s)

| workload | arenas MiB (vs baseline) | heap_peak MiB | rss MB (vs baseline) | cap | status |
|---|---|---|---|---|---|
| b1_hello_O0 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.8 (-6.1 %) | rss_mb<=32 | PASS |
| b1_hello_O1 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.9 (-6.8 %) | rss_mb<=32 | PASS |
| b2_json_fmt_O1 | 13.28 (-0.4 %) | 24.69 (+0.5 %) | 37.5 (-2.8 %) | rss_mb<=64 | PASS |
| b3_intrinsic_ops_O1 | 17.63 (+0.2 %) | 45.85 (+0.2 %) | 58.0 (-1.7 %) | rss_mb<=128 | PASS |
| b4_gen_large_O1 | 8.34 (+1.5 %) | 27.40 (+1.7 %) | 51.9 (-13.9 %) | rss_mb<=192 | PASS |

VERDICT: PASS round=0
