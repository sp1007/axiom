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

IN PROGRESS. Finding 1 (blocking, regression against HEAD): taking the guess back (`ClosureCapture.lent`) for an inner closure that a
spawned closure captures leaves a view of a dead stack frame in the thread: `thr_step.ax` (artifacts/T558i/qa1/g2_*.ax).

VERDICT: FAIL round=1
