# T558a QA

## Round 0

Compiler under test: `build-snap-T558a/build/axiomc2.exe` (sha256 `8a83d82d1f9b04a9`). I did not rebuild it: its 322 recorded input hashes
equal the snapshot sources, and the engineer's `build/build_a.log` ends with `FIXED-POINT (O1) OK` and `STAGE0-GUARD OK`.
HEAD compiler for comparison: `build-snap-T558a/build-base/axiomc2.exe`.

### Findings

The direct cases of the task work (struct, tuple struct, enum, nested, two parameters, bodies, function values, closures). The part that
moves the duty from the generic body to its callers (`copy_req_*`, `compiler/own/unsafe.ax`) misses callers. That is worse than HEAD:
HEAD rejects the body of `impl<T: Copy>` when it uses `self.v` twice; now the body is accepted, so each missed caller is a
**double drop in safe code**. For every route F1-F6 I built a program with one `R` used by such a body: HEAD rejects it with
`AX_MOVE_USE_AFTER_MOVE`; the new `build` accepts it and the exe prints `drop` twice for the same `R`. `run` rejects the same programs
(after monomorphization, with an error inside the callee), so interp and native disagree as well.

- **F1 (blocking)** `qa_method_own_param_err.ax`: `impl<T: Copy> H<T> { fn go<U>(self: Self, u: U) }`. Expected `AX_TRAIT_UNSATISFIED_BOUND`
  for `h.go(1)` with `h: H<R>` or `H<T>`; actual: accepted. Cause, `unsafe.ax:3945-3957`: `expr_substs` holds only the method's own arguments
  here, but they are stored in `binds` from index 0, where the impl's parameters belong; `copy_req_bind_call` is then skipped.
- **F1b (blocking)** `qa_method_own_param_ok.ax`: same cause, opposite effect. `H<i32>.go(R { x: 1 })` is valid and accepted by HEAD, and is
  now rejected, because `U = R` is tested against `T: Copy`.
- **F2 (blocking)** `qa_impl_trait_bound_err.ax`, `qa_trait_impl_bound_method_err.ax`, `qa_impl_trait_bound_routes_err.ax`: a bound of the impl that
  is not `Copy` itself (`impl<X: Vt> K<X>`, with `impl<T: Copy> Vt for H<T>`) is not checked for method calls, `where X: Vt` on the
  method, functions without receiver, or operators. `copy_req_check_use` passes only the function's own parameters to
  `copy_req_indirect_ok` (`unsafe.ax:3967-3974`), and returns early when no parameter needs `Copy` directly.
- **F3 (blocking)** `qa_need_through_two_impls_err.ax`: `K<H<T>>: V2` needs `H<T>: Vt`, which needs `T: Copy`. `copy_req_impl_ok`
  (`unsafe.ax:3836`) looks only at the `Copy` bounds of the first impl and does not follow its other bounds.
- **F4 (blocking)** `qa_need_supertrait_err.ax`: `impl<T> Sub for H<T>` with `trait Sub: Vt` is accepted although `H<T>: Vt` needs `T: Copy`.
- **F5 (blocking)** `qa_need_trait_args_err.ax`: `impl<T: Copy> Conv<H<T>> for i32`; the parameter occurs only in the trait arguments, which
  `copy_req_impl_ok` never matches.
- **F6 (blocking)** `qa_need_bare_param_err.ax`: `use2(t)` with `t: T` and no bound `T: Vt` is accepted; `copy_req_indirect_ok` skips bare parameters
  (`unsafe.ax:3906`). `good<T: Vt>` in the same test must stay accepted.
- **F7 (blocking)** `qa_where_instance_bound_ok.ax`: `fn use3<X>(x: H<X>) where H<X>: Vt { x.take(); }` is valid and runs on HEAD; now
  `x.take()` is rejected, because bounds on instance types in the caller's `where` are ignored.

Advice for the fix: F1-F7 are gaps of one hand-written, partial bound solver. A single recursive check "all bounds of the callee and of its
impl hold under the caller's bounds" (own and impl parameters, trait arguments, supertraits, nested impls) would close them together. The
alternative is to repeat the ownership check on concrete instances in `build`, as `run` already does. If neither fits the task, the
architect should decide.

### Acceptance

| Criterion | Result |
|---|---|
| `xfail: T558a` removed, test passes, grep empty | OK |
| `tests/run/copy_generic`, 3 modes, exact stdout | engineer's 3 files PASS; F1b and F7 fail |
| `tests/ui/copy_generic` | engineer's files PASS; 8 QA files fail (F1-F6) |
| fixed point, `memgate`, build time | log and engineer's memgate PASS checked; build time as reported (+1.2 %, before the last fixes), not measured again |
| mutation proof | OK, see below |
| report with exact files | OK, `taskctl changes` has no REFUSED line |

### Checks

- `axtest.py --no-cache -j 2 tests/run/copy_generic tests/ui/copy_generic`: `TOTAL 47 PASS 33 FAIL 14`; all 14 are QA tests of F1-F7.
- Mutation: in a scratch copy of the compiler bundle, `if (*ty).arg_count == 0` in `copy_facts_adt` became `if true` (the old early
  `return true`). Built with `axiomc2.exe -O1`. Copy tests plus the derive test: `TOTAL 48 PASS 13 FAIL 35`; without the 14 above, 21 results
  fail that pass on the real compiler, native modes of `drop_once` and `generic_bodies` included.
- 23 further probe programs (associated functions, function pointers, closures, view receivers, struct bounds, trait default bodies,
  associated types, valid counterparts). The ones that showed defects are in F2 and F7; two double drops of HEAD are now rejected
  (`h.get()` on `view<H<R>>`, concrete and generic).
- Snapshot refresh: bundles regenerated, no BUNDLES FAILED.
- Native evidence: with the mutated compiler `drop_once` and `generic_bodies` fail in `native` and `native-O1` on their stdout, so the native
  legs do check output.
- `python tools/taskgate.py --task T558a --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --json-out ...`
  (in the snapshot, 1391.5 s): exit 1.
  - `TOTAL 1341 PASS 1321 FAIL 14 SKIP 6 XFAIL 0`; 808 ids (own 38, affected 776, smoke 38). Failing ids: only the ten QA files below.
    Everything else passes, including 170 `mir`, 35 `typeck`, 29 `verify`, 45 `conformance` and 30 `selfhost` ids.
  - Affected set derived by the tool (`compiler/mir` etc. mapped to test groups); no unmatched changed file. 22 `selfhost` ids are deferred to
    the periodic full run. Smoke seed 3403759748.
  - Cache: 647 cached results, most of them from the engineer's run of this binary; 21 hits verified again, no mismatch.
  - archcheck clean, `MEMGATE PASS`, WEAK-NATIVE 0 among the task's tests.
  - JSON: `_workspaces/artifacts/taskgate-T558a.json`.

### Follow-ups (not caused by this task)

- The result of an overloaded operator is never dropped: `let c = a + b;` with `impl<X> Add for K<X>` returning `o` leaks its `R`; `a.add(b)` drops it.
  Same on HEAD, interp and native.

## Round 1

Compiler: `build-snap-T558a/build/axiomc2.exe`, sha256 `c56fc26f92f0936a`, `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK` (from the log). HEAD compiler: `build-base/axiomc2.exe`
(`ca3e0393deb1b1f4`; it lacks T528a and T558b). Each probe ran in five ways: `check`, `run --interp`, `build` at -O0, at -O1 and with `--low-memory`, and the output was compared.

**Result: FAIL.** The seven findings of round 0 are fixed, and I found no new double drop that this change causes. But two kinds of valid program that HEAD builds and runs are now rejected.

### Findings

- **F8 (blocking, regression)** `tests/run/copy_generic/qa_closure_copy_capture_ok.ax`: a closure that captures a `W<T>` with `T: Copy` in scope can be called only once.
  ```
  fn f<T: Copy>(w: W<T>) { let c = || eat(w); c(); c(); }     // f(W<i32> { v: 1 })
  ```
  Expected: runs, as at HEAD. Actual: `AX_MOVE_USE_AFTER_MOVE` at the second `c()` in check, run and build. The same happens with `self` in a method, with `where T: Copy`, and with a call in a loop.
  Cause: `compiler/types/check/exprs.ax:565` chooses the capture mode with `type_is_copy` during type checking, where `copy_scope` is 0, so the capture becomes `CAP_MOVE`, and
  `type_copy_facts` (`compiler/types/types.ax:1552`) calls such a closure never `Copy`. `exprs.ax` is not in the task's `paths:`. A possible fix inside the paths, which I did
  not test: let a `CAP_MOVE` capture follow the facts of the captured type, so the scope decides. Bare `T` and `[2]T` captures fail as well, but they also fail at HEAD.
- **F9 (blocking, regression)** `tests/run/copy_generic/qa_assoc_bound_copy_ok.ax`: when any bound in reach names a trait with an associated type, the first parameter is never `Copy`.
  ```
  fn f<T: Copy + Iterator>(w: W<T>) { eat(w); eat(w) }
  fn g<T: Copy, S: Future>(w: W<T>, s: S) { eat(w); eat(w) }  // the bound is on another parameter
  impl<T: Copy + Source> W<T> { fn two(self: Self) { let a = self; let b = self; } }
  ```
  Expected: accepted (acceptance criterion "accepted with `T: Copy`"; AXS-OWN-003). Actual: `AX_MOVE_USE_AFTER_MOVE`, although the bound is written there; the user has no way to satisfy it.
  Cause: `compiler/own/unsafe.ax:3571`, `mask & 0xFFFFFFFE`. The report lists it as a conservative case, but it reaches ordinary code, since std's `Iterator` and `Future` have
  associated types. The mask was needed because `T.Item` has the number of the first parameter. The per-instance check now covers that case in `build` and `run`; without the mask,
  `check` alone could accept a wrong use of `T.Item` until T599. Whoever removes it should confirm that with the probe `S: Copy + Src`, `let i = s.get(); eat(i); eat(i)`, `Item = R`.
- **F10 (error text, not blocking alone)** An error of the per-instance check names neither the instance nor a place in the user's code. For `impl<T: Copy> Drop for D<T>` that calls `twice(h)`,
  and `D<R>` in `main`, the only message is `use of moved value` inside `twice<T: Copy>`, a body that is correct as written. With `D<R>` and `D<R2>` in one program there is still one message, and
  nothing says which type is wrong. `run` and `build` print the same text; `check` accepts the single file, but reports the error for the same code in a package. The message should name the instance (`twice<R>`: `R` is not `Copy`).
  If this does not fit the task, the architect should file it.

### Checks

| Check | Result |
|---|---|
| F1-F7 of round 0 | fixed; all ten QA tests pass. Their file dates are those of round 0 |
| Double drop, lost drop, use after move | no new route caused by this task (below); two defects of HEAD found, see Follow-ups |
| `--jobs 1/4`, `-O1 --jobs 4`, `--emit=obj`, `--kind obj/dll`, `--format bin` (freestanding, kernel), two-module package | invalid instance rejected with exit 1, no output file. `--format bin` and the package were also tried with a valid instance: accepted |
| `--kind lib` | see below: the wrong body cannot run |
| Valid programs | F8 and F9 fail. Accepted: bounds through a supertrait, `where`, an associated type of the impl itself, concrete impls, `Range<T>`, `Vec`, `Box`, const items |
| Error text | F10 |
| Mutation: per-instance check removed | `build/p4/a.exe` (the implementer's compiler without the block, sha256 `33f5ee436c7796e0`): the build, low-memory and DLL tests of `drop_glue_need` fail, `run` passes |
| Mutation: check at the use removed | **not done**; it needs a compiler build, and the verdict does not depend on it. Due in the next round |

**Probes.** 139 programs, plus a few for artifact kinds and packages: generic traits with parameters, associated types, blanket impls, supertraits, closures, function pointers, const generics, recursion, patterns, `for`, `?`, async,
derived `Clone`/`PartialEq`/`Ord`, `Vec` and `Box`. Generic traits with parameters, which the implementer could not test, work: rejected at the call, or per instance when reached through a drop.
Not tested by value, because the program fails for another reason, at HEAD too: calls through a blanket `impl<T: Copy> Tr for T` (ambiguous method), a struct with a `[N]T` member (T598).
I did not get a valid probe for derived `Hash` or `HashMap`. Trait objects do not exist yet.

**`--kind lib`.** HEAD rejects the library with `D<R>`; now it is accepted with the undefined symbol `D$drop_I1E`. Linked into a program, that program does not start: the linker reads the name as an
import from `D.dll`. No library holds bodies of generic instances, not even valid ones, and HEAD is the same (`eat_I1E`, `AX_LINK_UNDEFINED_SYMBOL`). If the program has its own instance with the same
mangled name, the library calls that body. I saw no double drop in that case, only a missing one.

### Tests run and evidence taken over

- Run by me, uncached: `tests/run/copy_generic`, `tests/ui/copy_generic`, `tests/ui/derive`: `TOTAL 118 PASS 112 FAIL 6`; the six are F8 and F9 in three modes. On HEAD both tests pass in all modes.
- Run by me, uncached: the six `driver/dep_file/qa_cache_e2e_*` tests that timed out in the gate: `TOTAL 6 PASS 6`.
- Native evidence: `qa_drop_counts` fails on HEAD in `native` and `native-O1` on its stdout, so the native legs do check output.
- Taken over after reading log and JSON (`build/tg_r1.log`, `tg_r1.json`), not run again: `TOTAL 1493 PASS 1481 FAIL 6 SKIP 6`, 886 ids, 0 results from the cache, archcheck 0 violations,
  `MEMGATE PASS` (largest +1.5 %), WEAK-NATIVE 0 in the task's tests. The compiler hash is unchanged. All task sources and tests in the snapshot equal the main tree.
- Taken over: the implementer's wide run (`build/std_r1.log`), finished during this gate: `TOTAL 2139 PASS 2139 FAIL 0`.
- Because the verdict was already certain, I did not run a further uncached sample of the 886 ids.
- The four new test files were copied into the snapshot to run them; nothing else there was changed.

### Follow-ups (as at HEAD, not caused by this task)

- **Double drop in safe code, no generics needed; should get a high-priority task.** A closure that moves a captured value other than as a plain call argument can be called repeatedly:
  `let w = r(1); let c = |k: i32| w; let a = c(1); let b = c(2)` drops `R` three times; also `{ let z = w; }`, `w.take()`, `z.m(w)`, and `{ eat(h.v); eat(h.v) }` in one call. `check`, `run` and
  `build` accept all of them. `scan_expr_captures` marks a capture as moved only for a path that is a direct argument of a function call. I found no open task for it. For `W<R>`, HEAD lost the drops;
  now they happen three times, as for a plain `R`.
- Moves out of views (T589): `let a = p.v; let b = p.v` with a `W<R>` member dropped nothing at HEAD and now drops three times, as a plain `R` member does.
- `--kind lib` leaves generic instances undefined, and the linker takes `D$drop_I1E` for an import from `D.dll`, so the program links but does not start.

## Round 2

Compiler: `build-snap-T558a/build/axiomc2.exe`, sha256 `3aa5975a9af079e9`, `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK` (from `build/build_r2.log`). HEAD compiler for comparison: `build-base/axiomc2.exe`
(`ca3e0393deb1b1f4`; it lacks T528a and T558b). Each probe ran as `check`, `run --interp`, `build` at -O0 and -O1, and with the HEAD compiler; drops were counted from the output.

**Result: FAIL.** F8 and F10 are fixed. F9 is fixed for the programs of round 1, but the new tracking loses values, and then `build` accepts a **new double drop in safe code that HEAD rejects** (F11).
It also still rejects some valid programs that HEAD builds (F12).

### Must be fixed in this task

- **F11 (blocking, new double drop)** The marks of `own_find_item_locals` (`compiler/own/init.ax`) do not follow a `T.Item` that is written through a `mut_view`, unless the `mut_view` is itself a plain local or argument.
  With `T: Copy + Src` and `Item = R`:
  ```
  let mut o = Option.None;
  let mut c = || { o = Option.Some([s.get()]); };      // s.get() runs once: one R
  c();
  if let Option.Some(p) = o { let q = p; s.put(id(q)[0]); s.put(id(p)[0]); }
  ```
  Expected: `AX_MOVE_USE_AFTER_MOVE` at the second `p`, as at HEAD. Actual: `check` and `build` accept it, and the program drops the one `R` twice at -O0 and -O1. No line of it is a type error, so this is not the T599
  limit named in the report. `run` rejects it only because of the unrelated `AX_VERIFY_CALL_SIGNATURE` error of T599. Routes found, each with a failing test:

  | Route | Test | Cause |
  |---|---|---|
  | closure writes to a captured variable (also nested, or through a `mut_view` made inside it) | `qa_item_mut_capture_err.ax` | `own_mark_assign_items` does not go back into captures; what the closure body writes is never reported to the function around it |
  | function returns a `mut_view`: `*slot(mut_view(h)) = ...`, `fill(slot(..), item)` | `qa_item_returned_mut_view_err.ax` | `own_mark_call_items` has no way back from the result to the arguments |
  | `mut_view` inside a struct argument | `qa_item_stored_mut_view_err.ax` | the last loop of `own_mark_call_items` accepts only arguments of kind `TY_MUT_VIEW` |
  | `mut_view` inside a tuple argument | `qa_item_tuple_mut_view_err.ax` | as above |

  The same happens when the item belongs to another parameter (`f<T: Copy, U: Src>`) and with std's `Iterator`. Wrapped in a `W` instead of an array, the value is lost on the same routes; that double drop exists at HEAD too,
  but it is what this task is meant to close.

  Advice (not tested): two changes together. (1) Let the ownership check use the rule typeck already has in `tc_is_copy_here`: with an associated type in reach, the bare first parameter and arrays and tuples of it
  (`type_is_first_param`) are not `Copy`. HEAD never copies them either, so this is no regression, and it also closes the T599 cases below. (2) For `W<T>`, treat every type that contains a `mut_view` like a `mut_view`, link a returned
  `mut_view` to its arguments, and mark variables that a closure captures by `mut_view`.
- **F12 (regression, valid programs rejected)** `tests/run/copy_generic/qa_fold_accumulator_ok.ax`:
  ```
  fn fold<T: Copy, I: Iterator>(w: W<T>, it: I) { ... for x in it { acc = step(acc, x); show(acc); } show(acc); }   // fn step<A, B>(a: A, b: B) -> A
  ```
  HEAD builds and runs it; now `use of moved value` in check, run and build. `own_mark_call_items` marks the result of a call as soon as any argument is marked, although `step` returns the type of its first argument. The signature of
  the callee tells the two apart. With the parameters declared as `<I: Iterator, T: Copy>` the program is accepted, which no user can guess.

  Two rarer cases of the same kind can wait for T599: a closure with a parameter `x: W<T>` that uses `x` twice, and `mk(w, g)` with `g: fn(T) -> T`, whose result is then used twice. The report names only the bare `T`.

### Alternative asked for by the orchestrator: change (1) alone, without the tracking

Derived from the probe results and the code, not built or run. "Reach" means that a trait with an associated type is among the bounds.
- **I know of no program that would be worse than at HEAD.** One case is unchecked: a `@repr(C)` union with a member of type `T`. HEAD never copies it in a generic body, and `type_is_first_param` does not look into it. The rule should cover it too.
- Rejected as at HEAD: all of F11 (its values are arrays and tuples) and the T599 programs `pull`/`give`, `g(s, i: T)` and `|x: T| s.put(x)`.
- Accepted as at HEAD: F12, the closure with a parameter `x: W<T>`, and `mk(w, g)`. The programs of the round 1 finding F9 stay accepted, since they copy only a `W<T>`.
- Double drop as at HEAD, but **worse than the present state**: a `W` that holds a `T.Item`. This compiler rejects `let w = W { v: s.get() }; let a = w; s.put(a.v); s.put(w.v);`, also through closures, `mut_view(w)` or `w.v = s.get()`;
  without tracking they build and drop twice. The tests `assoc_item_wrapped_err`, `assoc_item_closure_err` and `assoc_item_nested_closure_err` would fail, probably `assoc_item_in_closure_err` too. They would need `xfail: T599`.
- Stricter than now, as at HEAD: a bare `T: Copy` used twice in a function with reach is refused.

So this variant has no known regression, but it leaves the hole of this task open for `W<T.Item>` until T599. That is a scope decision for the architect.

### Can be a follow-up

- **The `pull` limit (T599): acceptable until T599, but the report describes it wrongly.** It says the value is "never dropped". With a second helper it is dropped twice:
  `fn give<T: Src>(s: T, i: T) { s.put(i) }`, then `let i = pull(s); give(s, i); give(s, i);` in a body with `T: Copy + Src`. HEAD rejects that body. The same holds for `g<T: Copy + Src>(s: T, i: T)` that calls `give` twice, and for
  `let p = |x: T| s.put(x); p(t); p(t)`. I do not count these as blocking, because each needs a signature that is a type error typeck should refuse, and HEAD already does the same without this task:
  - `let i = pull(view(s)); give(view(s), i); give(view(s), i);` in `main`, with `s: S`, drops one `R` twice at HEAD.
  - With an `Item` of 48 bytes and a `T` of 4 bytes, one single `pull` and `give` crashes at HEAD (0xC0000005); the new generic form crashes in the same way.
  - Even a correct program is miscompiled at HEAD: `let i = s.get(); s.put(i)` with that 48-byte `Item` hands over wrong contents (last field 2 instead of 6).

  **T599 should get a high priority:** generic code over associated types corrupts memory in safe code, independent of `Copy`. Change (1) above would also close the new cases.
- F10: the error still points into the generic body, not to the user's code. For an associated function without `self` the message says `go`, not `D<R>.go`.
- At HEAD as well: a closure in a generic impl method that calls a trait method on another parameter (`impl<A> K<A> { fn go<U: Src>(.., s: U) { let c = || s.put(s.get()); c() } }`) fails with `AX_LINK_UNDEFINED_SYMBOL: get` in `build`
  and exit 101 in `run`.

### Checks

| Check | Result |
|---|---|
| F8 | fixed. 23 probes (two captures with one bound, bounds of the method, the impl or `where`, nested, passed on, stored in a struct, copied closure, loops, drop glue, `W<R>`): 22 as expected, one had a syntax error of mine. No new double drop |
| F9 | fixed for round 1's programs; F11 and F12 are new |
| F10 | fixed: one error per wrong instance, each naming type and instance (`twice<R>`, `twice<R2>`, `twice<i32, (R, i32)>`), the same text in `run` and `build`. `check` does not see drop glue in a single file |
| Tracking holds for | `let`, tuples, arrays, structs, `Option`, `if let`, `match`, branches, `loop` with `break`, `while`, `for`, generic `id`, closures that return or take the value, supertraits, `where`, two associated types, generic traits, impl and method parameters, default methods (rejected in `build`, `check` waits for T591) |
| Not testable | async functions that use `T.Item`: the build fails with `AX_VERIFY_CALL_SIGNATURE`, at HEAD too |
| Still like HEAD, other tasks | `*q` through a view (T588), closures that move a capture by `s.put(w)` (T558i) |
| QA tests of earlier rounds | unchanged (file dates before this round, equal in both trees), all pass |
| Mutation (check at the use; F9 tracking; F8 change) | **not done**: there was too little free memory for a compiler build for two hours, then the builds were stopped on the orchestrator's instruction, because the tracking code will change. Due in the next round |

### Tests run and evidence taken over

- Run by me, uncached: `tests/run/copy_generic`, `tests/ui/copy_generic`, `tests/ui/derive`: `TOTAL 151 PASS 144 FAIL 7`; the seven are the new tests of F11 (4) and F12 (3 modes). By direct builds at -O0 and -O1, HEAD
  reports the expected error at the marked line of all four F11 tests and runs the F12 test correctly.
- Run by me, uncached: 60 ids drawn from the gate's list (seed 558, without selfhost, copy_generic and derive): `TOTAL 99 PASS 99`. `archcheck`: 0 violations.
- Taken over after reading log and JSON (`build/tg_r2.log`, `tg_r2.json`), not run again: exit 0, `TOTAL 1527 PASS 1521 FAIL 0 SKIP 6`, 910 ids, 0 from the cache, `BASELINE OK`, `MEMGATE PASS`, WEAK-NATIVE 0 in the task's tests.
- Taken over: the implementer's wide run on this compiler (`build/std_r2.log`): `TOTAL 2139 PASS 2138 FAIL 1`. The one failure is `driver/dep_file/qa_cache_e2e_stdunused.test`, over its 10 s limit (T799a). According to
  the orchestrator it passes alone; my own rerun of it was stopped before it ended.
- The five new test files were copied into the snapshot to run them; nothing else there was changed.

## Files changed
- tests/run/copy_generic/qa_assoc_bound_copy_ok.ax
- tests/run/copy_generic/qa_closure_copy_capture_ok.ax
- tests/run/copy_generic/qa_drop_counts.ax
- tests/run/copy_generic/qa_fold_accumulator_ok.ax
- tests/run/copy_generic/qa_method_own_param_ok.ax
- tests/run/copy_generic/qa_where_instance_bound_ok.ax
- tests/ui/copy_generic/qa_generic_trait_param_err.ax
- tests/ui/copy_generic/qa_impl_trait_bound_err.ax
- tests/ui/copy_generic/qa_impl_trait_bound_routes_err.ax
- tests/ui/copy_generic/qa_item_mut_capture_err.ax
- tests/ui/copy_generic/qa_item_returned_mut_view_err.ax
- tests/ui/copy_generic/qa_item_stored_mut_view_err.ax
- tests/ui/copy_generic/qa_item_tuple_mut_view_err.ax
- tests/ui/copy_generic/qa_method_own_param_err.ax
- tests/ui/copy_generic/qa_need_bare_param_err.ax
- tests/ui/copy_generic/qa_need_supertrait_err.ax
- tests/ui/copy_generic/qa_need_through_two_impls_err.ax
- tests/ui/copy_generic/qa_need_trait_args_err.ax
- tests/ui/copy_generic/qa_trait_impl_bound_method_err.ax

VERDICT: FAIL round=2

## Round 3

New compiler: `build-snap-T558a/build/axiomc2.exe` (sha256 `329893032be3dc81`). HEAD: the cached official `-O1` compiler of the HEAD sources, `axiomc2_O1_a72d35cdcefb54a0.exe` (`c66828b85e9b8001`), not the
older `build-base`. Each probe ran with both compilers as `check`, `run --interp`, `build` at -O0, at -O1 and at -O1 `--low-memory`; drops were counted from the output.

**Result: PASS.** Must-fix items: none.

### 1. "Never less safe than HEAD"

- **Reading:** `type_copy_facts` / `type_is_copy` against HEAD's version, all kinds, cache and `bare` flag included: every "yes" is a "yes" at HEAD. The solver, the capture mode and `drop_type_may_copy` use `ok && !bare`. I skimmed
  the added part of `own/unsafe.ax`; I did not read its 1400 lines closely.
- **Attack:** 207 programs of the earlier rounds and of the architect, and about 160 new ones (some of them failed to parse and prove nothing). **No program that HEAD refuses is accepted.** All programs of F8, F9, F11 and F12 behave as required.
- **Second comparison:** 149 of the new programs were built at -O1 with the new compiler, and again with HEAD's compiler after removing `@derive(Copy)`, that is with plain owning structs. Where both ran, the drops were identical in every case.
- **Correction of the claim:** it holds for `type_is_copy`, not for every program. HEAD never dropped a `W<R>` at all (it leaked), so `W<R>` now also meets the faults HEAD has for plain owning types. Example:
  `fn f<T>(a: W<T>, b: W<T>) { let mut x = a; let c = || { x = b; }; c(); eat(x); }` leaks at HEAD and now drops `b` twice. With a plain struct or a bare `T`, HEAD drops twice too. This is T558i ("assignment" is in its list), out of scope here,
  and no reason to fail; but it makes T558i more urgent.
- Covered: closures (nested, stored in a struct, in a generic wrapper, by value, view and mut view, called on one path), associated types through another parameter, supertraits, default methods, arrays, tuples, unions, enums, `while let`,
  recursion between generic types, instances in both orders, async, `Vec`, `spawn`, `dyn` views. `--kind dll`: three programs built (one refused as it must be), not loaded.
- **Not testable:** closures as return values (`-> impl Fn`) and `impl Trait` arguments do not parse in this compiler. Programs with values of an associated type cannot run in the interpreter (`AX_VERIFY_CALL_SIGNATURE`, HEAD too).

### 2. Valid programs refused

- The refusals against HEAD are second uses of a non-`Copy` `W<..>`, moves while a closure still views the value, instances that break a bound, and `limit_item_copy_wrapped`. The other limit of D6 was not among the differences at this HEAD.
- **One valid case is missing in ADR-0067 D6:** `fn f<T: Copy>(x: T) { let k = W { v: || eat(x) }; let a = k; let b = k; }`. The closure takes a bare `T`, so it is not `Copy` (D6 rule 1), and then neither is the `W` around it.
  HEAD accepted it only through the hole this task closes. The practical form, passing such a wrapper twice to `call<F: Fn>(p: Pred<F>)`, is refused at HEAD too; a closure that captures a `W<T>` or only reads `x` works. I judge it a consequence of rule 1, not a new
  fault. Read literally, rule (2) of the task's verdict rules could count it; the architect should add it to D6.
- `W<Option<i32>>` and `W<Plain>` used twice are refused as well; that is the intended rule of ADR-0066.
- Limits: SPEC-10 AXS-OWN-003 names the bare `T` and points to D6; the two refused programs stand only in D6. The messages are correct but do not say what to write instead ("use of moved value", "the trait bound is not satisfied"),
  as at HEAD. See follow-ups.
- std, compiler and examples: taken from the fixed point and the gate; `examples/json_fmt` also built by me.

### 3. `xfail: T599`

The five files are exactly those the task lists. HEAD accepts the four `assoc_item_*` programs too and refuses `bare_param_copy.ax` with the same error. T599 names both causes and requires `grep "xfail: T599"` to be empty.

### 4. Evidence

| Check | Result |
|---|---|
| Logs read, not repeated | `build_r3.log`: `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`; `tg_final.log`: exit 0, `TOTAL 1417 PASS 1404 FAIL 0 SKIP 6 XFAIL 7`, `BASELINE OK`, `MEMGATE PASS`, archcheck clean |
| Run by me, uncached | `copy_generic`: `TOTAL 124 PASS 117 FAIL 0 XFAIL 7` (with my three new files); `derive/`: 43 PASS; `instance_move_check`: 20 PASS; `examples/json`: 1 PASS; archcheck 0 violations |
| Mutations (logs read, not repeated) | a: 44 FAIL, b: 10, c: 15, d: 14 FAIL and 3 XPASS (`TOTAL` counts these as 17 FAIL; the report's "17, and 3 XPASS" counts them twice) |
| `taskctl.py changes T558a` | no `REFUSED` |
| Snapshot | the changed product files equal those of the main tree |
| Greps of the acceptance list | `OWN_ITEM_`, `item_locals`, `item_reach`, `type_is_first_param` and `xfail: T558a`: empty |
| Native evidence | `qa_owner_counts_more.ax` prints other text with HEAD's compiler, so its native legs check something |

### 5. CPU time (acceptance: at most 5 % worse)

User + kernel time of the process, both official `-O1` compilers, same input, alternating; other agents were using the machine.

| Input | Pairs | HEAD, s | New, s | New / HEAD |
|---|---|---|---|---|
| `check` of the compiler bundle | 9 | 817.9 in total, best 71.7 | 800.7 in total, best 60.9 | total 0.98; median of the pairs 0.97 (0.78 to 1.15) |
| `build -O1` `examples/json_fmt` | 6 | 8.40 in total | 8.03 in total | 0.96 |
| `build -O1` `intrinsic_ops.ax` | 6 | 29.4 in total | 28.8 in total | 0.98 |
| `build -O1` generated program, 9986 lines | 6 | 4.51 in total | 4.64 in total | 1.03 |

- **Settled: no sign of a slowdown over 5 %.** `check` covers the stages this task changes most (type check, ownership check). Single pairs scatter by more than 5 %, so this excludes a clear slowdown, not one of a few percent.
- The control by untouched stages was not possible: `check` prints no pass times. The full build pair was not measured: the build lock was taken by other tasks the whole time.

### Follow-ups
- **T558i:** raise its urgency (see 1); add `x = b` with a captured `W<T>` as a test.
- **ADR-0067 D6:** add the case of section 2.
- **Messages (REQ-OWNER-014):** for a second use of `W<T>` or a refused bound, name the type and say what to write (`T: Copy` on the function; until T599, wrap a bare `T`).
- Two `@derive(Copy)` types that contain each other with growing arguments (`*const N<W<T>>`) make the compiler run until the 90 s limit, at HEAD too.
- `scratchpad/T558a/out/prof.ax` with the compiler of T799k: **not done** (needs the build lock). The cause of that crash is still open.

## Files changed
- tests/run/copy_generic/qa_owner_counts_more.ax
- tests/ui/copy_generic/qa_async_twice_err.ax
- tests/ui/copy_generic/qa_closure_in_wrapper_err.ax

VERDICT: PASS round=3
