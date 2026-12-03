# T454a report

## Summary
A zero-field struct marked `@derive(Copy)` is now Copy end to end: it is never moved and never dropped
(SPEC-03; SPEC-10 AXS-OWN-003). The `xfail: T454` repro is renamed to `tests/std/num/empty_copy.ax` and
passes in interp, native and native-O1. A negative test shows that an empty struct **without**
`@derive(Copy)` is still moved.

### Root cause (not typeck, traits or own)
`@derive(Copy)` was always recognised: `type_is_copy` (compiler/types/types.ax) returns true and MIR
reads the place with `copy`. The fault was in **drop elaboration**. `mir_type_needs_drop_cached`
(`compiler/mir/drop.ax`, TY_STRUCT branch) has a *fieldless-resource rule*: a struct with no field list
always needs drop. The drop goldens rely on this rule (`struct Res {}` is the standard droppable stand-in in
`tests/selfhost/drop/fixtures` and `tests/run/drop/*`), so it stays. The rule ran before any Copy check,
so a fieldless `@derive(Copy)` struct got `drop(_1)` right after its first `copy _1`. Its next read then
hit a dropped local, and the verifier reported `AX_VERIFY_USE_AFTER_MOVE`. MIR before the fix:
```
_1 = aggregate(variant#0, []);
_2 = copy _1;
drop(_1) -> [return: bb1, unwind: bb0];
bb1: { _3 = copy _2; ...
```
Fieldless `@derive(Copy)` enums were not affected (the enum branch has no such rule), and neither were
non-empty Copy structs. Both are covered by the new test anyway.

### Fix
In the TY_STRUCT branch the order is now:
1. A user `impl Drop` → needs drop.
2. `type_is_copy` → does not need drop.
3. No fields → needs drop (the rule stays for non-Copy empty structs).
4. Otherwise, check the fields.

`impl Drop` is checked first so that an ill-formed Copy + Drop struct is still dropped, not silently left
undropped; the missing diagnostic for that case is T454c. The Copy check is bound to a `let` because a
struct literal inside an `if` condition (`if f(TypeId { v: x }, ...)`) does not parse.

axiom0 has the same rule and is not changed. It is frozen after T087, bootstrapping does not need the fix,
and the suite runs `axiomc2`.

### Other changes
- The repro `tests/std/num/empty_copy_xfail.ax` is renamed to `tests/std/num/empty_copy.ax` (it is not
  referenced by `gen_tests.py`) and its `xfail:` line is removed. It now also covers a generic empty Copy
  struct, by-value calls and fieldless Copy enums, with an exact `stdout: ok 3\nB\n`.
- New negative test `tests/std/num/empty_no_copy_moved.ax`: `struct Token {}`; a second use is
  `AX_MOVE_USE_AFTER_MOVE`. The ownership pass rejects it before the verifier runs.
- `tests/std/num/gen_num.py`: the comment above `TryFromIntError` said the bug still existed and cited
  `empty_copy_xfail.ax`. It is replaced. `std/core/convert.ax` was regenerated (comment-only diff),
  `std/core/num.ax` is unchanged, and `gen_num.py --check` exits 0.

## Files changed
- compiler/mir/drop.ax
- tests/std/num/empty_copy_xfail.ax
- tests/std/num/empty_copy.ax
- tests/std/num/empty_no_copy_moved.ax
- tests/std/num/gen_num.py
- std/core/convert.ax

## Tests
All runs are in `build-snap-T454a` on HEAD b1018c28 plus this change set. `taskctl snapshot` skipped the
three lock-only files, so I copied them in by hand and checked them with `cmp` against the main tree. I
then regenerated the bundles with `bundles.py regen --root build-snap-T454a`. `axiomc2` was built with
`tools/bootstrap.py --stage0 build/axiom0.exe --stage 2`: stage 1 186 s, stage 2 (O1) 863 s, peak 4.1 GB,
sha256 48bdc2108304ffb6. It is copied to `build/axiomc2.exe`.
- Own tests, `axtest --compiler build/axiomc2.exe --exclude-requires axiom0-internal -j 2 -v --filter
  std/num/empty`: TOTAL 4 PASS 4. Passing: `empty_copy.ax` in interp, native and native-O1;
  `empty_no_copy_moved.ax`.
- Mutation check: the pre-fix `axiomc2` reports `AX_VERIFY_USE_AFTER_MOVE` at `let c = a` in
  `empty_copy.ax`, so the test detects the bug.
- Regression slice, axiomc2 with `--baseline`. Filters: run/drop, ui/drop, run/own, ui/own, std/num,
  run/drop_arm_scope, run/drop_in_place_glue, pattern_multi_binding, array_copy, selfhost/drop/
  (`qa_drop_all` in 3 modes runs the ported drop.ax), run/copy, ui/move, run/move.
  Result: **TOTAL 436 PASS 431 FAIL 0 SKIP 1 XFAIL 4**, BASELINE OK, WEAK-NATIVE 0. The 4 XFAIL are
  T454b's (`trait_dispatch_xfail.ax` in 3 modes and `into_xfail.test`).
- `selfhost/drop/drop_oracle.test` (axiom0-internal, run with axiom0): PASS. The C oracle and the port
  goldens agree; no fixture has a fieldless Copy struct.
- `python tests/std/num/gen_num.py --check`: exit 0.
- `grep -rn "xfail: T454" tests std`: only T454b's `gen_tests.py:930`, `into_xfail.test` and
  `trait_dispatch_xfail.ax`; this task's file is no longer listed.
- taskgate, in the snapshot: `python tools/taskgate.py --task T454a --compiler build/axiomc2.exe --build-dir build
  --exclude-requires axiom0-internal -j 2 --json-out _workspaces/artifacts/taskgate-T454a.json` →
  **TASKGATE exit=0**.
  - axtest: `TOTAL 674 PASS 570 FAIL 0 SKIP 100 XFAIL 4`. The affected set comes from compiler/mir → tests/verify, mir,
    the selfhost bundles that include drop.ax, std/num and the smoke draw.
  - Failing ids: none; BASELINE OK; archcheck clean (252 files, 0 violations).
  - Cache: verification sample of 20 hits, no mismatch.
  - WEAK-NATIVE: 3 in the run, 0 among the task's own or changed tests.

## Spec deviations
none

## Follow-ups
- T454c (already filed): reject `@derive(Copy)` together with `impl Drop`. Not implemented here.

## Round 1

### QA F1 (T454a-qa.md round 0): verifier and elaboration disagree
`compiler/verify/verifier.ax` (`verify_type_needs_drop_from_thir`) calls `mir_type_needs_drop` with an
**empty** `StrInterner`. With it, `type_is_copy` cannot read the `@derive(Copy)` attribute name. Drop
elaboration (real interner) said "no drop" for an empty Copy struct, while the verifier still said "needs
drop". So any function with such a local and a droppable local got `AX_VERIFY_MISSING_DROP`.

### Fix (inside `compiler/mir/drop.ax` only; the verifier is untouched)
- The Copy decision for struct types now goes through `drop_struct_is_copy`, so it no longer depends on
  which interner the caller passes.
- `DropNeedsCache` is the per-THIR cache in `thir.interner.scratch[2]`. It gets a per-TypeId table
  `copy_states` (1 = Copy, 2 = not Copy) and a fill mark `copy_filled`.
- The fact depends only on the type, so the table is **not** reset when the cache key changes (hir head,
  db or method count).
- Whenever a caller passes a real interner (`str_in.len > 0`), `drop_copy_fill` records the Copy fact of
  every struct type interned since the last fill. This happens in drop elaboration, which always runs
  before the verifier on the same THIR.
- A caller with an empty interner reads the recorded fact. If the type is not recorded (a THIR that never
  saw a real interner, or a THIR without the cache), it falls back to `type_is_copy`, which is the
  previous behaviour.
- Result: the verifier and elaboration give the same answer for every type, including an empty Copy struct
  nested in a struct, tuple, enum or array.
- `compiler/verify/verifier.ax` and `compiler/types/typeck.ax` are not touched.
- Note: QA's alternative, passing the real interner from the verifier, would need verifier.ax, which is
  not in this task's locks. It would also make the cache's empty-interner fallback the only remaining
  path, so the drop.ax-side table is kept either way.

### Round 1 tests (build-snap-T454a)
The snapshot is on HEAD 8cfa2445 plus the change set. The lock-only files and QA's 4 tests were copied in
by hand, and the bundles were regenerated. axiomc2 was rebuilt with `bootstrap.py --stage 2`: stage 1
162 s, stage 2 1139 s, sha256 f6037ae16418f1ec.
- Own tests and QA tests (`-v --filter std/num/qa_t454a --filter std/num/empty`): **TOTAL 12 PASS 12**.
  - `empty_copy.ax` passes in 3 modes, and `empty_no_copy_moved.ax` passes.
  - `qa_t454a_copy_and_droppable_locals.ax` and `qa_t454a_copy_drop_interplay.ax` pass in interp, native
    and native-O1; both failed in round 0.
  - `qa_t454a_generic_empty_no_copy_moved.ax` and `qa_t454a_holds_copy_no_copy_moved.ax` pass.
- Group run with axiomc2 and `--baseline`, `-j 2`. Filters: run/drop, ui/drop, run/own, ui/own, std/num,
  pattern_multi_binding, array_copy, selfhost/drop/, selfhost/verify/, verify/ (tests/verify), run/copy,
  ui/move, run/move.
  - Result: **TOTAL 492 PASS 487 FAIL 0 SKIP 1 XFAIL 4**, BASELINE OK.
  - The 4 XFAIL belong to T454b.
- `selfhost/drop/drop_oracle.test` (axiom0): PASS.
- taskgate: `python tools/taskgate.py --task T454a --compiler build/axiomc2.exe --build-dir build
  --exclude-requires axiom0-internal -j 2` → **TASKGATE exit=0**.
  - axtest: `TOTAL 679 PASS 575 FAIL 0 SKIP 100 XFAIL 4`.
  - Failing ids: none; BASELINE OK; archcheck clean (252 files, 0 violations).
  - Cache: verification sample of 20 hits, no mismatch.
  - WEAK-NATIVE: 0 among the task's own or changed tests.
- QA's 4 tests are listed in T454a-qa.md's own Files changed list and are not repeated here.

STATUS: COMPLETE round=1
