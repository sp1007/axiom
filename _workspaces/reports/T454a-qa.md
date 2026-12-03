# T454a QA

## Round 0

### Checks performed (all inside `build-snap-T454a`; main tree untouched)
- `taskctl.py changes T454a`: 7 `stage` lines (report, drop.ax, convert.ax, empty_copy.ax, empty_copy_xfail.ax,
  empty_no_copy_moved.ax, gen_num.py), no REFUSED line. OK.
- Snapshot files are byte-identical (`cmp`) to the main tree for drop.ax, convert.ax, both test files, gen_num.py;
  `build/axiomc2.exe` (12:49) is newer than `compiler/mir/drop.ax` (12:29). OK.
- `python tests/std/num/gen_num.py --check` in the snapshot: exit 0. OK.
- `grep "xfail: T454"`: not listed for `empty_copy.ax` (report). OK.
- Own tests, `axtest --compiler build/axiomc2.exe -j 2 -v --filter std/num/` (51 ids): `empty_copy.ax` PASS in interp,
  native and native-O1; `empty_no_copy_moved.ax` PASS (AX_MOVE_USE_AFTER_MOVE). The 4 XFAIL are T454b's.
- Native evidence (4a): `empty_copy.ax` has an exact `stdout: ok 3\nB\n`. Mutation in the snapshot only (copy
  `zz_mut_empty_copy.ax` with the expectation changed to `...\nA\n`, `--no-cache`): FAIL in interp, native and native-O1
  (`expected ok 3\nA\n ... actual ok 3\nB\n`), file removed afterwards. The native leg is live.
- Code review of the new order in `mir_type_needs_drop_cached` (impl Drop, then Copy, then fieldless, then fields):
  - The cache is indexed by the interned `TypeId`, so each monomorphised instance has its own slot, and
    `type_is_copy` for a struct/enum depends only on the `@derive(Copy)` attribute of the def. No dependence on
    type arguments, so the cache key is fine.
  - `type_is_copy` is attribute-only: `@derive(Copy)` on a struct with a non-Copy field (or `W<Guard>` with a
    `@derive(Copy) struct W<T> { x: T }`) is "Copy" regardless of the fields. Such a program is ill-formed. Before the
    patch it was rejected with AX_VERIFY_USE_AFTER_MOVE, now with 6 x AX_VERIFY_MISSING_DROP (still rejected, only the
    wrong diagnostic). Note, not a FAIL; belongs to T454c/T558 (reject `@derive(Copy)` with a non-Copy field).
  - Generic empty non-Copy struct and a struct that holds an empty Copy struct stay move types
    (my tests `qa_t454a_generic_empty_no_copy_moved.ax`, `qa_t454a_holds_copy_no_copy_moved.ax`: PASS).
  - Fieldless Copy enums: the enum branch is unchanged. Enum with payload: unchanged.
- Native-evidence of the engineer's tests: OK (exact stdout; ui test expects a diagnostic).

### Findings

**F1 (BLOCKING). The patch makes drop elaboration and the MIR verifier disagree about an empty `@derive(Copy)` struct;
any function that has such a local and also a droppable local is rejected with AX_VERIFY_MISSING_DROP.**
- Repro (new test `tests/std/num/qa_t454a_copy_and_droppable_locals.ax`, 3 modes FAIL; scratch `g1.ax`):
  ```
  struct Guard {}
  impl Drop for Guard { fn drop(self: mut_view<Guard>) { print("h\n"); } }
  @derive(Copy)
  struct Mark {}
  fn main() -> i32 { let m = Mark {}; let g = Guard {}; print("end\n"); 0 }
  ```
  Result with the T454a `axiomc2`: `4 x error[AX_VERIFY_MISSING_DROP]: missing drop for owned local at return`
  (`fn main`, line 6), exit 1 in interp, native and native-O1. A compiler built before the patch (the main tree's
  `build/axiomc2.exe`, dated 2026-11-17, so only an indication, not an exact HEAD baseline) prints `end\nh\n`.
  `inspect --emit=mir` shows the cause: the old MIR drops the Mark local after its `copy`; the patched MIR does not.
- Same failure for: `struct Holder { m: Mark, g: Guard }` built and left to drop (`t_h1`), `(Mark, Guard)` tuple,
  `enum R { Ok(Guard), Err(Mark) }` with `R.Ok(Guard {})` or `R.Err(Mark {})`, and a fn returning such a Holder. A
  struct with only a Mark field and no droppable local passes (so the engineer's tests and the 431-test slice do not see it).
- Root cause: `compiler/verify/verifier.ax:2586-2596` (`verify_type_needs_drop_from_thir`) calls `mir_type_needs_drop`
  with an EMPTY `StrInterner` (`interner_new()`; the only caller in `compiler/` that does so, the others in
  `lir/builder.ax` and `mir/async_lower.ax` pass the real one). The new step `type_is_copy(TypeId, thir, str_in)` in
  `compiler/mir/drop.ax:~635-640` reads the `@derive` attribute name through `str_in`, so with the empty interner it
  returns false, Mark falls through to the fieldless rule, and the verifier still says "needs drop" while elaboration
  (real interner) now says "does not". The verifier's drop-flag/ownership pass (`verify_mir_own`,
  `is_droppable` at verifier.ax:3684 and the move check at ~2902) then expects a drop for the Copy local.
- Expected: elaboration and verifier agree. Fix options (owner's call, drop.ax is locked by the task, verifier.ax is not):
  make the verifier pass the real string interner (or a way to know Copy without it), or add the verifier file to the
  task's `locks:`. The regression tests must stay as described below.
- Not a cache issue: `drop_get_needs_cache` is keyed on thir plus hir head and db, and the verifier supplies its own
  empty hir, so the two callers do not share answers. The divergence is purely the missing interner.

### Tests added (kept in the main tree; copied into the snapshot, `taskctl snapshot` not rerun because the verdict is FAIL)
- `tests/std/num/qa_t454a_copy_and_droppable_locals.ax` (run, interp+native; stdout `end\nh\n`): minimal repro of F1. FAIL now.
- `tests/std/num/qa_t454a_copy_drop_interplay.ax` (run, interp+native; stdout `end\nh\nd\nd\n`): Copy marker in a droppable
  container, `Phantom<Guard>` copies, arrays/tuples of Copy empties, empty droppable struct and generic droppable struct
  drop once. FAIL now (same F1); expected to pass after the fix.
- `tests/std/num/qa_t454a_generic_empty_no_copy_moved.ax` (ui): PASS.
- `tests/std/num/qa_t454a_holds_copy_no_copy_moved.ax` (ui): PASS. (The ownership pass reports only the first
  AX_MOVE_USE_AFTER_MOVE per compile, hence two files.)

### Not run (verdict already FAIL, the regate after the fix runs them)
`taskgate` (affected set of compiler/mir/drop.ax, selfhost groups, smoke), the drop/own/move/copy groups, archcheck.
The report's claim of 431/436 and TASKGATE exit 0 is not contradicted, but those sets contain no test that combines an
empty Copy struct with a droppable local, which is exactly the gap F1 shows. After the fix the regate must run
the groups `run/drop`, `ui/drop`, `selfhost/drop/`, `selfhost/verify` plus `tests/verify`, because the fix likely touches the verifier.

## Files changed
- tests/std/num/qa_t454a_copy_and_droppable_locals.ax
- tests/std/num/qa_t454a_copy_drop_interplay.ax
- tests/std/num/qa_t454a_generic_empty_no_copy_moved.ax
- tests/std/num/qa_t454a_holds_copy_no_copy_moved.ax

## Follow-ups
- `@derive(Copy)` on a type with a non-Copy field (or generic instance with a non-Copy argument) is accepted by the
  type checker and `type_is_copy`, then fails in the verifier with a confusing diagnostic (AX_VERIFY_MISSING_DROP
  after T454a, AX_VERIFY_USE_AFTER_MOVE before). Suggest the architect extend T454c / T558 (AX_DERIVE_FIELD_BOUND).
- The verifier's empty-interner `mir_type_needs_drop` call is a latent trap for any future string-dependent check in drop.ax.

VERDICT: FAIL round=0

## Round 1

### Setup
- `taskctl.py changes T454a`: 12 `stage` lines (report, QA file, drop.ax, convert.ax, the 3 num tests + removed xfail
  file, gen_num.py, my 4 tests); no REFUSED. Only WARN lines: my 4 `qa_t454a_*` tests are outside the task's
  `paths:` (they are QA-owned and listed in my `## Files changed`, so they belong to this commit).
- Snapshot `build-snap-T454a`: `compiler/mir/drop.ax` is byte-identical to the main tree (cmp); the snapshot
  `build/axiomc2.exe` (sha256 f6037ae16418f1ec, 16:49) was built from it: `axiomc2.exe.inputs.json` records the same
  sha256 for `compiler/mir/drop.ax` (912a4f46...) as the file on disk. No rebuild was needed.
- Round 0 finding F1 (AX_VERIFY_MISSING_DROP when an empty `@derive(Copy)` local sits next to a droppable local) is
  FIXED: `qa_t454a_copy_and_droppable_locals.ax` and `qa_t454a_copy_drop_interplay.ax` PASS in interp, native and native-O1;
  `empty_copy.ax` (3 legs), `empty_no_copy_moved.ax` and my two ui tests PASS.

### Review of the fix (`drop_copy_fill`, `drop_struct_is_copy`, `copy_states`)
- Real interner (`str_in.len > 0`): fills `copy_states[v]` (1 Copy / 2 not) for every struct TypeId interned since the
  last fill and answers with `type_is_copy`. Empty interner (verifier): reads the table, falls back to `type_is_copy`
  when the slot is 0 or there is no cache. The table is never reset when the needs-drop cache is reset (hir head / db /
  method count changes), which is right because the fact depends only on the def's attribute. Indexing is by interned
  TypeId, so monomorphised instances have own slots; `Ph<Guard>` and `Ph<i32>` agree because Copy is attribute-only.
- Where the fallback (old behaviour, i.e. the F1 divergence) can still apply:
  1. No cache at all: `drop_get_needs_cache` returns null for a THIR without the `6usize` drop-indexed sentinel in
     `expr_methods`, with `expr_methods.cap == 0`, or with synthetic unit-test head impls (symbol 999999/7001).
     Real compiles do not hit it: a program with no `impl` at all (`@derive(Copy) struct Mark {}; struct Res {}`) is
     accepted in interp, native and -O1. Only hand-built THIRs of selfhost/verify unit tests can; those PASS.
  2. A struct TypeId interned after the last fill and verified before any later real-interner query. Elaboration
     always queries the function's local types with the real interner before `verify_mir_drop_flags` (pipeline.ax:3341,
     interp_opt/session.ax:1366, backend session), and a query that reaches the struct branch fills up to the current
     `interner.len`, so types created lazily by monomorphisation during `mir_build_fn` are covered.
  3. `verify_mir_own` runs BEFORE elaboration for the first function of a compile (pipeline.ax:3322), so with an
     empty table it still sees an empty Copy struct as droppable (old behaviour), while later functions see it as not
     droppable. This is order-dependent but harmless: with no drop flags yet nothing in `verify_mir_own` turns the
     difference into an error. Shown by the multi-function test below, which has a Mark+Guard function first.
- Probes run in the snapshot (scratch files, all produced the expected stdout and exit code, no AX_VERIFY_* error):
  generic instances `Ph<Guard>`/`Ph<i32>`, a struct holding a generic Copy field, a const of an empty Copy type, a closure
  capturing a Mark, five functions in one compile with a Mark+Guard pair in each (generic instances created for later
  functions), in `run --interp`, `run` (native), `run -O1` and `run -O1 --verify-each --interp`. `inspect --emit=mir|hir|thir`
  and `check` on a program with an empty Copy local plus a droppable local give no verifier error (the unrelated
  `AX_CONST_OVERFLOW` of my `const V = cmk()` probe is a const-eval limit, not this task). The compiler has no executable
  comptime MIR with locals, so that path is not applicable. Conclusion: the fallback does not reintroduce
  AX_VERIFY_MISSING_DROP in any real pipeline path I could reach; it exists only for synthetic THIRs.

### Test runs (all in the snapshot, `-j 2`, axiomc2 f6037ae16418f1ec)
- Groups: `--filter std/num/ run/drop ui/drop run/own ui/own run/copy ui/move run/move array_copy pattern_multi_binding
  selfhost/drop/ selfhost/verify/ verify/` with `--baseline`: `TOTAL 492 PASS 485 FAIL 2 SKIP 1 XFAIL 4`. The 2 FAIL were
  `selfhost/drop/qa_drop_all.ax [interp]` and `selfhost/own_mir_verify/qa_own_mir_diff_interp.ax [interp]`, both
  `exit code 1` with EMPTY stderr, in a run sharing the machine with other builds (other agents' `axiomc2`/`axiomc1`
  processes at 800 K+ CPU seconds). Re-run alone (same command, 6 legs): `TOTAL 6 PASS 6 FAIL 0`, BASELINE OK, and both
  passed again in the taskgate below. Treated as load-related (empty stderr, interp leg of the two heaviest tests,
  not reproducible), but recorded here as a **watch item**: if either fails again with an unchanged tree it is a
  non-determinism finding. The 4 XFAIL are T454b's. SKIP 1 = `drop_oracle.test` (axiom0-internal; the engineer ran it with axiom0: PASS).
- taskgate: `python tools/taskgate.py --task T454a --compiler build/axiomc2.exe --build-dir build --exclude-requires
  axiom0-internal -j 2 --extra std/num/qa_t454a_copy_drop_multi_fn` (the `--extra` id was rejected as UNKNOWN-ID because
  it lacked `.ax`; the file is in the std/num affected set anyway): **TASKGATE exit=0**, `TOTAL 683 PASS 579 FAIL 0 SKIP 100
  XFAIL 4`, wall 3628 s, BASELINE OK, failing ids none, archcheck clean (252 files, 0 violations), cache sample 20 of 103 hits
  with no mismatch, WEAK-NATIVE 3 in the run and 0 in the task's own/changed tests, `UNMATCHED` none. The affected
  set included `selfhost/drop/qa_drop_all.ax`, `selfhost/own_mir_verify/*`, `selfhost/verify/*`, `selfhost/mir/*`, `tests/verify`
  and std/num (rule: grep/map for compiler/mir/drop.ax and the generated bundles that embed it).
- New QA test `qa_t454a_copy_drop_multi_fn.ax` (run, interp+native, `exit: 6`, exact stdout `h h h h end h`): PASS in
  interp, native and native-O1 (run with `--no-cache`).
- Native-evidence mutation (snapshot only, copies removed afterwards, `--no-cache`): `zz_mut_multi.ax` (`exit: 7` instead
  of 6) FAIL in all three legs (`exit code 6, expected 7`); `zz_mut_multi2.ax` (stdout `Xnd` instead of `end`) FAIL in all
  three legs with a byte diff. Round 0 mutation of `empty_copy.ax` (`B` to `A`) also failed in all three legs. The native
  legs check exit codes and exact stdout.
- `gen_num.py --check`: exit 0 (round 0, files unchanged since).
- Leftover processes: none of mine running; scratch outputs removed.

### Findings
None blocking. Notes: (a) the verifier's empty-interner call remains a latent trap (a root fix would pass the real
interner in `verify_type_needs_drop_from_thir`, which needs verifier.ax in a task's locks); (b) round-0 follow-up on
`@derive(Copy)` with a non-Copy field still stands for T454c/T558; (c) the two interp-leg failures above, watch item.

## Files changed
- tests/std/num/qa_t454a_copy_and_droppable_locals.ax
- tests/std/num/qa_t454a_copy_drop_interplay.ax
- tests/std/num/qa_t454a_generic_empty_no_copy_moved.ax
- tests/std/num/qa_t454a_holds_copy_no_copy_moved.ax
- tests/std/num/qa_t454a_copy_drop_multi_fn.ax

VERDICT: PASS round=1
