# T799g QA

## Round 0

No finding against the task. "old" = the cached compiler of HEAD 998051fc: all 340 source hashes in its input manifest equal `git show 998051fc:<file>`;
sha256 a132422fe7ad4bde. "new" = `build-snap-T799g/build/axiomc2.exe`, sha256 5a237b2fe30fbd11.

### The binary belongs to the sources
- All 340 hashes in `build/axiomc2.exe.inputs.json` equal the files in the snapshot (checked again after the last refresh); `build_axiomc.py` reports REUSED.
- Own rebuild: bundle made from the snapshot, compiled by the old compiler at `-O1`: 5a237b2fe30fbd11, the same bytes as the gate's compiler.
- The five changed compiler files are byte-equal in the main tree and the snapshot. `taskctl changes`: no REFUSED line.

### Acceptance
- Byte identity: `-O1` old = new = 5a237b2fe30fbd11; `-O0` old = new = b8f3e2904540797e (I ran the old compiler at both levels, the new one at `-O0`; new at
  `-O1` is the implementer's FIXED-POINT run). `FIXED-POINT (O1) OK` and `STAGE0-GUARD OK`: read in `T799g-fullbuild.log`, not repeated.
- `check` with `--std-root std` on every `.ax` file under 400 kB in tests, std, examples and tools (4360 files; 3323 accepted, 1037 rejected):
  exit code, stdout and stderr equal on every file.
- `compile_speed --workload scale --runs 2`, lock held, typeck 2x to 4x: old 3.046 to 13.106 s (exponent 2.11), new 0.545 to 1.127 s (1.05; limit 1.4). 4x is 11.6 times
  faster (limit 3).
- Growth guard `typeck_scaling.py` (ratio; limits 12 for paths, 8 for impls):

  | compiler | paths | impls | result |
  |---|---|---|---|
  | before T799e (`compiler/types` and `compiler/traits` as in 08b5e34e; one sample, one round) | 28.87 | 12.37 | FAIL, both shapes |
  | HEAD | 6.07 | 25.88, 20.05 | FAIL, impls |
  | new | 6.65 | 5.56 | OK |

- Removing `typeck_growth` loses nothing: its generated program equals the `paths` program of the new guard except for the comment line; same limit, sizes and
  rounds. The new compiler also passes the old script (5.24).
- memgate small corpus PASS in my gate. The full corpus (self-build 947 MB, cap 1024) is the implementer's log, not repeated.

### Task gate (own run)
`python tools/taskgate.py --task T799g --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2` in the snapshot, with my tests:
exit 0, 355 ids (own 11, affected 319, smoke 38; deduplicated), `TOTAL 596 PASS 591 FAIL 0 SKIP 5 XFAIL 0`, BASELINE OK, failing ids none, archcheck 0 violations,
WEAK-NATIVE 0 in own tests, unmatched files none, MEMGATE PASS. Cache: 255 cached, 20 of 185 hits verified again, no mismatch. 19 long selfhost ids are deferred
to the periodic full run by the tool's rule. Affected set: derived by the tool from the map rows of `compiler/types` and `compiler/traits`.
Log: `_workspaces/artifacts/T799g-qa-gate.log`; measurements: `T799g-qa-measure.log`.

Native evidence: in the snapshot I changed the expected stdout of `impl_choice_specific_first_run.ax` and `qa_first_use_run.ax`; both failed in interp, native and
native-O1 (6 FAIL); restored: 23 of 23 pass.

### Adversarial comparison, old against new
- Random programs: 500 seeds. Each has 2 to 5 traits (generic, supertraits, defaults), trait and inherent impls on structs, enums, generic instances, aliases,
  primitives, tuples, arrays, views, function pointers and type parameters, bounded generic functions, and all items in random order. `check` equal in every
  step (53,721 diagnostics: ambiguous, unknown method, unsatisfied bound, overlap). After removing the rejected calls all 500 programs build to
  byte-identical executables, and native output equals the interpreter's. 0 differences.
- Written by hand, all equal (diagnostics; executables at `-O0` and `-O1` where accepted): impls whose self type leaves diagnostics or inference variables behind
  (`impl P<i32>` for a two-parameter struct: the same 13 repeated errors), supertrait diamond, overlap, `Send`/`Share`/unsafe/negative impls, same names in
  three modules with private impls, operators, index and `for` before the first method call, impls after `main`, method calls in `const` and `static`, closures, derive.
- `@intrinsic`: wrong signature, unknown name, duplicates, on impl members, trait members, trait defaults (reported again for each instance), `drop`, extern members,
  a struct and an impl: same diagnostics, same order. By reading: both conditions are pure, so their order cannot change the result.

### Review of the index
- `receiver_matches_impl_self` accepts a pair only for the same `TypeId`, a view whose pointee is the self type, two views with the same pointee, the same struct or enum
  definition, or tuples of the same size. Views are interned by kind and pointee alone, so two `view` types with one pointee have one `TypeId`.
  Each case is in the receiver's bucket, the pointee's bucket or the untyped list. No missing case found.
- Key tags differ in the low three bits; the table has room for every key, so probing ends. Members: impls before traits, first in item order, as in
  `tc_fn_enclosing_impl`. The self type of an impl is set at one place before the bodies are checked, and in async lowering after type checking.

### Follow-ups (both fail the same way with the HEAD compiler; not caused by this task)
1. `check` crashes with a stack overflow (0xC00000FD) when the array length in the self type of an impl calls a method:
   `struct S { a: i32 }`, `impl S { fn n(self: view<Self>) -> usize { 3 } }`, `impl [S { a: 4 }.n()]u8 { fn d(self: view<Self>) -> i32 { 15 } }`, `fn main() -> i32 { 0 }`.
2. A closure in a trait's default method that calls a required method passes `check`, then `build` stops with `AX_LINK_UNDEFINED_SYMBOL: run`:
   `trait Run { fn run(self: view<Self>) -> i32` / `fn two(self: view<Self>) -> i32 { let f = |q: i32| q + self.run()` / `f(1) } }`, an impl for a struct, `a.two()`.
3. 160 diagnostics of the random programs were `AX_VERIFY_CALL_SIGNATURE` from `check` (an internal verifier error on user code), the same with both
   compilers. I did not reduce a case, and the generator was in the scratch folder and is deleted.

### Note
After the gate a cleanup command of mine (`git checkout -- .` inside the snapshot) reverted the task's edits there. The main tree was not touched. I restored the
snapshot with `taskctl snapshot` and checked it against the binary's manifest (0 mismatches). The gate and the guard runs used copies or binaries that this did not change.

## Files changed
- tests/perf/typeck_scaling/qa_first_use_run.ax
- tests/perf/typeck_scaling/qa_intrinsic_members_ui.ax
- tests/perf/typeck_scaling/qa_modules_run/axiom.toml
- tests/perf/typeck_scaling/qa_modules_run/src/a.ax
- tests/perf/typeck_scaling/qa_modules_run/src/b.ax
- tests/perf/typeck_scaling/qa_modules_run/src/main.ax
- tests/perf/typeck_scaling/qa_receiver_kinds_run.ax

VERDICT: PASS round=0
