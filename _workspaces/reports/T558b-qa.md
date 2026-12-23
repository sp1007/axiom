# T558b QA

## Round 0

FAIL on F1 and F2. The task gate was cut short on the orchestrator's instruction after 8 of 827 ids, so this round does not show that the
other affected tests pass (see "Task gate"). The next round must run the complete gate.

### Findings
- **F1 (MAJOR, memory safety): derived `Clone` drops the original's payload.** An enum with an array payload (also inside a
  tuple or a named variant) whose elements have `Drop`: `clone` clones the elements, then drops the originals, which are
  dropped again at the end of their scope. Safe code, no diagnostic, same in interp, native -O0 and -O1.
  Repro `tests/run/derive_bodies/qa_clone_enum_array_payload.ax`, `enum Arr { Empty, Two([2]D) }`:
  expected `c1 c2 |d101 d102 |d1 d2`, actual `c1 c2 d1 d2 |d101 d102 |d1 d2`.
  Likely cause (read, not proved by a fix): `mb_expr_is_pure_sym_place` (`compiler/mir/builder.ax`) has no `HIR_EXPR_INDEX` case,
  so `view(__a0[0])` in the guard counts as a possible move and `mb_match_has_moving_guard` keeps an owning temporary
  of the scrutinee. The hand-written guard `E.R(x) if x[0].id == 5` has the same double drop at HEAD (binary `ca3e0393`),
  so the lowering defect is older; the derived body relies on it. `dx_expand_clone` (`compiler/types/check/derive_ops.ax`)
  indexes the binding directly; `eq` and `cmp` go through a view local and are correct.
  Breaks acceptance 1 (Clone with independent drop) and 2 (array members), and the Scope line on arrays.
- **F2 (MAJOR, regression): derived impls of a type with a const parameter are unusable.** For
  `@derive(PartialEq, Ord, Clone) struct Tagged<const N: usize> { k: D }`: `a.clone()` and `a.cmp(..)` give `AX_TYPE_UNKNOWN_FIELD`; with
  `PartialEq` alone `a == b` passes `check` and interp, and the native build fails with `AX_LINK_UNDEFINED_SYMBOL: eq_...`.
  With a `T` parameter as well (`A<T, const N>`), interp panics with `unresolved function call`.
  Repro `tests/run/derive_bodies/qa_const_param.ax`: the HEAD compiler prints the expected output in all three modes.
  Cause: the text generator wrote the bare header `impl Clone for Tagged`; the new one writes
  `impl<const N: usize> Clone for Tagged<N>`, which the compiler does not match (a hand-written impl of that form fails at HEAD too).
  This is not the `[N]T` member gap of T598: no array is involved.
  Where the lookup goes wrong (from the code and one probe, no fix tried): `find_method_in_scope` (`compiler/traits/solver.ax`) finds the
  method, because it compares only the struct definition. `check_expr_method_call` in `compiler/types/check/calls.ax` then drops it when
  `tc_method_impl_matches_receiver` fails: `type_matches_impl_self_exact` compares the arguments of `Tagged<N>` and `Tagged<3>`. A literal
  `3` is encoded as the array type `[3]usize`, but the parameter `N` in the impl header is lowered to its declared type `usize`
  instead of a type parameter, so the pattern has nothing to bind and the kinds differ. Probe: for a hand-written `impl<const N: usize> A<N>`, the
  receiver `A<3>` gives `AX_TYPE_UNKNOWN_FIELD`; the receiver `A<usize>` finds the method.
  File I believe needs the change: `compiler/types/check/items.ax`, the generic-argument loop of the type path lookup (about lines 490-527): the
  `!found_const` branch calls `hir_type_to_typeid`, which returns the type of the symbol `N` (set near line 3157). It should give
  the parameter type of `N`. That file is inside `paths:`; `solver.ax` probably needs no change. Interp, MIR (`mb_impl_matches_receiver_exact`)
  and mangling use the same types and must be tested too. The alternative is the bare header again for const parameters.

### Checks
| Check | Result |
|---|---|
| `taskctl.py changes T558b` | no REFUSED line; no generated bundle listed |
| `build_axiomc.py --out build-qa --full-chain --stage 3 --opt O1` in the snapshot | `FIXED-POINT (O1) OK`, sha256 `2fc65aed319984cb...`, identical to the engineer's binary |
| stage-1 peak | peak_commit 4465.3 MB, peak_ws 3977.2 MB, below the 4608 MB cap |
| `grep "parse_synthetic_item\|DERIVE_IMPL_" compiler/syntax/parse.ax` | empty |
| `AX_TYPE_RETURN` in `enum_payload_all_traits_err.ax` | removed; only obsolete annotations and comments changed in the six ui files (diff read) |
| `tests/mir/derive_bodies/enum_eq.mir` | start read (indices 0/1, inequality returns 0, then payload); not every block checked |
| tests cited for REQ-CORE-653..659 | the files exist; their content was not reviewed again |

Mutation proof. Both mutants are the snapshot's compiler bundle with one edit in `derive.ax`, built with -O1, then run on the four programs:
| Mutant | enums | structs | member_kinds | clone_drop |
|---|---|---|---|---|
| enum `eq` returns `true` | FAIL (`unit eq TTTTT`, expected `TFFTF`) | matches (no enum) | FAIL (`payload TTT`) | FAIL (`compare: TTLbad`) |
| last member skipped in eq/cmp/hash | FAIL (`single eq TT ord EEE`) | FAIL (`named eq TTF ord EEGL`) | FAIL (`array TTF EEG`) | FAIL (`compare: TTE`) |

`enums`, `structs` and `clone_drop` ran in interp, -O0 and -O1; `member_kinds` in interp and -O1. The first `member_kinds` run crashed because
the mutants had the default 1 MB stack; it was repeated with the normal 64 MB reserve and the table shows that run.

Adversarial programs, interp = -O0 = -O1, results by hand (kept in `qa_derive_edges.ax` unless marked "probe"): early return of eq/cmp on
move-only array and tuple payloads; struct clone with nested arrays; empty enum, empty payload lists, single variant; `0.0 == -0.0`; members named
`state`/`other`; 500-element arrays; i128 limits; recursion through a raw pointer; 250 variants and a 12-member payload (probe); union, `view`
and function pointer members in `Clone` (probe); generic instance nested in itself (probe). All correct.

### Requirements
The task asks that a requirement without evidence is reported as open, and the report does that, so the open ids are not a finding.

### Task gate
**Cut short: 8 of 827 ids finished, 819 not concluded.** Command:
`python tools/taskgate.py --task T558b --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2` (own 75, affected 799,
smoke 38; 108 under selfhost), started 01:17, stopped on 2026-12-23 after about two hours because the CPU was shared with two other gates.
- 7 PASS: `selfhost/fixedpoint/fixedpoint.test`, `selfhost/driver/qa_driver_full_interp.ax`, `selfhost/driver/qa_driver_full_native.ax`,
  `selfhost/obj_link_driver/qa_obj_link_driver_smoke.ax`, `selfhost/obj_link_driver/qa_obj_link_driver_diff.ax`, `selfhost/drop/qa_drop_all.ax`,
  `selfhost/backend/qa_backend_interp.ax`.
- 1 not concluded: `selfhost/stage1/stage1_bootstrap.test` failed at 601 s, its step limit, under load. Not repeated alone (orchestrator's decision).
- No result from this gate for archcheck, memgate, the smoke set, the WEAK-NATIVE check and the four formatter oracles. The stage-1 peak above comes
  from my own build, not from memgate.
- My three tests were run directly with the compiler, not by the runner: `qa_derive_edges` gives the expected output in the three modes, the other two
  fail as described. The expectation-mutation check of a native test was not done; the compiler mutants above failed in the native builds.
- The engineer's earlier full run on the same compiler (1464 results, 5 failures, reported as fixed) is the engineer's evidence, not mine.

### Follow-ups (architect)
- Re-map REQ-CORE-645, 646, 647 (generation cache identity: no cache exists) and 649 (parallel generators: none exist).
  643, 644, 648 and 650 have the evidence this task prescribes (`derive_rebuild.test`), for full builds only.
- F1: the older guard lowering defect is in `compiler/mir/builder.ax`, inside `paths:`. If it is fixed there, add a test of the hand-written guard as well.
- Older defect, same at HEAD: using a variant with index >= 256 overflows the compiler's stack (`Big.V299` of a 300-variant enum, exit 0xC00000FD).
- Older defect, same at HEAD: `(1, d) == (1, d)` drops the elements inside `eq` (std tuple impls move out of views); derived
  `W<T>` with `T = (i32, D)` inherits it. Belongs with T589.
- A member type with an inherent `eq` or `clone` next to the trait method gives `AX_TRAIT_AMBIGUOUS_METHOD` at the derive argument.

VERDICT of round 0: FAIL (F1, F2).

## Round 1

FAIL on F3. F1 and F2 are fixed for every case tried. The complete task gate was not started and the full chain was stopped after stage 1, both on the
orchestrator's instruction, because they will run on the compiler with the F3 fix. Compiler tested: `build/axiomc2.exe`, sha256 `d2db6c02...`;
HEAD compiler for comparison: `ca3e0393...`.

### Findings
- **F3 (MAJOR, silent wrong result where HEAD reports an error; not found in round 0): derived operations on a `[N]T` member whose length is
  a const parameter do nothing.** `==` is always `true`, `cmp` always `Equal`, equal hashes, and `clone` gives an empty array. HEAD rejects such
  struct definitions at the `@derive` line (`AX_TYPE_OPERATOR` / `AX_TYPE_UNKNOWN_FIELD`). Repro with real storage; prints `T` in interp, -O0 and -O1, expected `F` or an error:
  ```
  @derive(PartialEq)
  struct A<const N: usize> { v: [N]i32 }
  @repr(C)
  union U { raw: [3]i32, z: i32 }
  @intrinsic unsafe fn address_of<T>(val: T) -> *const T { 0 as *const T }
  fn at(p: view<[3]i32>) -> view<A<3>> { unsafe { *(address_of(p) as *const view<A<3>>) } }
  fn main() -> i32 { let p = [1, 2, 3]; let q = [4, 5, 6]; t(at(view(p)).eq(at(view(q)))); print("\n"); 9 }
  ```
  In safe code: `fn mk<const N: usize>(t: i32) -> A<N> { A<N> { v: [t; N] } }`, `mk<3>(5) == mk<3>(6)` is `true` natively (interp exits 127, an older T598 defect).
  Cause: `tc_expand_derive_op` (`compiler/types/check/derive_ops.ax`) takes `parts` from `array_len`, which is 0 for a const parameter (`eval_array_len_expr`),
  and then treats the member as an empty array. The body is expanded once, before instantiation, so correct array lengths from T598 would not repair it.
  Breaks the Scope line "every member class ... including arrays" and is the defect this task was opened for (`==` always true).
  Decision (orchestrator): reject a derive on such a member, with an error at the member that says what to write instead; T598 adds the loop
  expansion and removes the error. A real `[0]T` member must stay accepted.
  Test: `tests/run/derive_bodies/qa_const_len_array_err.ax`. It fails today: `check` reports no error, 7 are expected. The runner requires a
  code name, so the annotations carry `AX_TYPE_UNSUPPORTED_IN_BOOTSTRAP` as a placeholder that the engineer may replace.

### Checks done in round 1
Results were written by hand and compared in interp, native -O0 and native -O1, by running the compiler directly (not `axtest`).
| Check | Result |
|---|---|
| F1, derived `Clone`/`PartialEq`/`Ord` with array payloads: arrays of arrays, of tuples, of derived enums, named variants, type parameter | correct, every value dropped once (`qa_clone_nested_arrays.ax`) |
| F1, hand-written guards through a view: `view(x[1])`, `x[0] == y`, `x[0] == x[1] && ..`, element clone, loop over elements, computed index, `cmp` | 6 guards, every value dropped once |
| Guards that move a payload | 16 forms give `AX_MOVE_USE_AFTER_MOVE`, exactly as at HEAD |
| Guard with `mut_view(x[..])` | not covered: my two programs were rejected with `AX_TYPE_ASSIGN_IMMUTABLE` |
| F2, derives: parameter alone and with `T`, member `A<N>`, members `A<3>` and `A<4>`, `[2]A<N>` in a variant, call in a generic function | correct (`qa_const_nested.ax`); `A<3> == A<4>` is `AX_TYPE_MISMATCH` |
| F2, hand-written: trait impls for `A<N>` and `P<T, N>`, inherent methods with `view` and `mut_view`, call through a bound | correct |
| `AX_TYPE_UNSUPPORTED_IN_BOOTSTRAP` for the value of `N`: 32 small programs, HEAD and snapshot compared | no program that ran at HEAD is rejected. One change: a method that reads `N` and is never called compiled at HEAD and is an error now; it could not be called at HEAD |
| `len(x)` of an array payload in a guard | interp 1, native 0, the same at HEAD (T558g) |
| Stage 1 with the T794 tools | `STAGE1-BUNDLE: reduced (2489 functions stubbed)`, no fallback WARNING, peak_commit 3192.9 MB, peak_ws 2718.3 MB (cap 4608 MB) |

There is no `PartialOrd` in std; `Ord` was checked instead.

### Open for round 2, on the final sources
- Regression tests for F3 pass; F1 and F2 tests still pass; all QA tests through `axtest`.
- The COMPLETE task gate (827 ids or more), including archcheck, memgate, smoke, WEAK-NATIVE and the four formatter oracles. No QA round has completed it;
  the engineer's run on a0819bc (0 failures) is the engineer's evidence.
- Full chain to the fixed point. In this round only stage 1 was built. In round 0 the chain was complete, on the sources of round 0.
- Stub list (`tests/perf/memory/stage1_stubs.txt`): it worked for these sources. Check again for the WARNING after the F3 fix (refresh is T796).
- Expectation-mutation check of one native test.

### Follow-ups (architect)
- T598: since F2 is fixed, methods can be called in which an array length `N` counts as 0: `let v = [0i32; N]; len(v)` prints 0 for `A<3>`. The same
  happens at HEAD in a generic function. T598 should cover methods, and the loop expansion in derived bodies.

VERDICT of round 1: FAIL (F3).

## Round 2

PASS. F1, F2 and F3 are fixed. The complete task gate ran; its three failures outside the baseline were examined one by one and none is
attributed to this task.

Compiler: `build/axiomc2.exe`, sha256 `5f5b0f22...`;
HEAD compiler for comparison: `ca3e0393...`.

### Checks done in round 2
Expected results were written by hand and compared in interp, native -O0 and native -O1.
| Check | Result |
|---|---|
| Own full chain (`build_axiomc.py --out build-qa --full-chain --force --stage 3 --opt O1`) | `FIXED-POINT (O1) OK`, `5f5b0f22...`, identical to the binary under test; stage 1 peak_commit 3197.5 MB, peak_ws 2721.0 MB; no T794 fallback WARNING |
| `taskctl.py changes T558b` | no REFUSED line |
| F3, ways past the derive check: `[(N)]`, alias of an alias, generic alias, tuple next to `[0]T`, union, `comptime N`, associated type, repeated `@derive` | all rejected. `[N + 1]`, `[{ N }]`, `[N as usize]` are `AX_TYPE_ARRAY_SIZE` |
| F3, member `W<[N]i32>` of a derived generic struct | `check` accepts it, native build stops with `AX_LINK_UNDEFINED_SYMBOL: eq`: no silent result (known follow-up, see below) |
| F3, methods: closure, struct pattern, nested tuple, `Self` | all rejected |
| Valid programs near the check: const item `N` as a length while another struct has a parameter `N`; raw pointer to `[N]T`; const-generic buffer with a pointer | accepted, correct values |
| `for` over an expression with a type error: 31 forms, also nested, in closures, ranges, views; `while`, `while let`, `if let`, `match` | each reports its error, no crash. At HEAD `for e in a.m` ends with exit 127 and no message |
| F1, F2: clone of owning array, tuple and named payloads in a type with a const parameter, hand-written guard `x[0].id == 5` | correct, every value dropped once |
| `Clone`/`PartialEq` of a generic tuple struct with owning generic enums; `Ord` over every payload form; exact `Hash` call sequence | correct |
| `Debug`, `Default` | not derivable by this task (T559) |
| Expectation mutation of three tests (hash value, ordering, comparison) | each FAILS in interp, native and native-O1 |

### Task gate (complete, finished 2026-12-23 17:44, 3 h 26 min)
`python tools/taskgate.py --task T558b --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2` in the snapshot at HEAD fe1a68cf:
845 ids (own 91, affected 816, smoke 38), `TOTAL 1507 PASS 1498 FAIL 3 SKIP 6 XFAIL 0`, 527 results from the cache, no cache mismatch.
archcheck 0 violations, memgate PASS (5 workloads), WEAK-NATIVE 0 in the task's tests, no unmatched file. Skipped: 4 native variants after T472,
2 tests that need axiom0-internal.
| Failing id | In the gate |
|---|---|
| `selfhost/fixedpoint/fixedpoint.test` | both fixed points OK, then `check --json` differs on `bug_struct_no_name.ax` (axiomc1 stub #02477) |
| `selfhost/stage1/stage1_bootstrap.test` | step 4 hit its limit of 900 s at `-j 2` |
| `selfhost/obj_link_driver/qa_obj_link_driver_diff.ax` [native-O1] | the compiler died with 0xC0000005 after 892 s |

Reruns, one after the other:
| Failing id | Rerun | Conclusion |
|---|---|---|
| `fixedpoint.test` | Scratch copy of the oracle that differs only by `--full-stage1-bundle` in `ba_args`: `FIXEDPOINT-PARITY OK json_checked=17 run_checked=8`, O1 `5f5b0f22...`, O0 `abe76731...`. The reduced `axiomc1` of T528a, T651 and T066b stops at the same stub #02477 on the same file | T794, not this task |
| `stage1_bootstrap.test` | alone, `--no-cache --timeout-scale 6`: PASS, the whole test in under 9 minutes | load |
| `qa_obj_link_driver_diff.ax` [native-O1] | the same compile alone, 4 times: exit 0 each time, executables byte-identical (`862cfb58...`), each prints the expected line and exits 0. Peak commit 942 MB | not reproducible; most likely memory exhaustion, see below |

**The crash.** Under a memory limit on the process (Windows job object), the compiler ends exactly as in the gate, 0xC0000005 without a message: at 100, 200
and 300 MB after 2 to 3 s, and at 900 MB (just under its peak) after 666 s. The HEAD compiler (`ca3e0393...`) does the same at 100, 200 and 300 MB. So running out of
memory gives this symptom, and that defect is older than this task. Three other agents were working when it happened, and T085 recorded such
crashes of this test under memory pressure. This is an inference: the free commit at the moment of the crash was not recorded.
T651's gate had a CRASH of `selfhost/interp_opt/qa_interp_opt_interp.ax` [interp] without this change. It can have the same cause; I did not examine it.

### The two kinds of program that compile at HEAD and are errors now
- An uncalled method that uses `[N]T`: accepted. At HEAD it cannot be called, so nothing that worked is lost.
- `Drop.drop` that uses `[N]T`: accepted. At HEAD `drop` of an `A<3>` prints `len(self.v)` as 0 natively and `run --interp` crashes, so the error
  replaces a silent wrong result. Only an array of length 0 was right.
- One more of the same kind, not named in the report: `Drop.drop` that reads the value `N` ran at HEAD and printed 100 for `A<3>` in all three
  modes. The error is right there too.

### Notes, not blocking
- Minor, over-strict: a derived tuple member that holds a real `[0]T` next to a pointer to `[N]U`, such as `([0]i32, *const [N]i32)`, is rejected although
  it has no array of unknown length. HEAD rejected derives on such members too. It goes away with T598.
- An associated type `type Out = [N]T` in an `impl` with const parameters is rejected with the message for methods. The rejection is right.
- Before the fix of round 2, a program with `for e in a.m` (unknown field) ended the compiler with exit 127 and no message.

### Follow-ups (architect)
- `tests/selfhost/fixedpoint/fixedpoint_oracle.py`: add `--full-stage1-bundle` to `ba_args`. Until then every gate that selects the test fails.
- The compiler should report running out of memory instead of ending with an access violation. The gate cannot tell the two apart.
- `tools/axtest.py` walks the whole shared cache at the end of a run (`prune`): more than a minute even for one test when the disk is busy.
- Derived impls of `W<T>` with `T` an array: `check` passes, then `AX_LINK_UNDEFINED_SYMBOL: eq` natively and a panic in `run`.
- `for e in a` over a value that is no iterator also gives a misleading `AX_TYPE_UNREACHABLE` warning, the same at HEAD.

## Files changed
- tests/run/derive_bodies/qa_clone_enum_array_payload.ax
- tests/run/derive_bodies/qa_clone_nested_arrays.ax
- tests/run/derive_bodies/qa_const_len_array_err.ax
- tests/run/derive_bodies/qa_const_len_paths_err.ax
- tests/run/derive_bodies/qa_const_len_shadow.ax
- tests/run/derive_bodies/qa_const_nested.ax
- tests/run/derive_bodies/qa_const_param.ax
- tests/run/derive_bodies/qa_derive_edges.ax
- tests/run/derive_bodies/qa_for_iterable_forms_err.ax
- tests/run/derive_bodies/qa_hash_sequence.ax
- tests/run/derive_bodies/qa_ord_generic.ax

## Verdict

VERDICT: PASS round=2
