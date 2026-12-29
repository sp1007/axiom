# T588a QA

## Round 0

Gate run independently in `build-snap-T588a` on Linux with `python3 -j 2`. The
implementation report ends with `STATUS: COMPLETE round=0`; `taskctl.py changes
T588a` exits 0 and stages exactly the report plus the 11 files listed there.

### Build and gate evidence

- `python3 tools/build_axiomc.py --stage 3`: `FIXED-POINT (O1) OK`, sha256
  `47515e6f9e2168eccc8ca265196f3d1b7f2ef69dbe8aa29c29f19a85bd6e05b4`,
  8,011,008 bytes, peak about 859 MB per stage. Linux uses the seed chain, so
  there is no local `STAGE0-GUARD` leg; a Windows-target smoke cross-build
  (`tests/run/str/hello.ax`) produced a PE32+ x86-64 executable.
- `python3 tools/taskgate.py --task T588a --compiler build/axiomc2 --build-dir
  build --exclude-requires axiom0-internal -j 2 --json-out
  _workspaces/artifacts/taskgate-T588a.json`: exit 1. Planned 586 ids (own 26,
  affected 538, smoke 33, deduplicated); results `TOTAL 1028 PASS 927 FAIL 1
  SKIP 100 XFAIL 0`. Own tests were 28/28 PASS and smoke 54/54 PASS. The sole
  taskgate failure was `mir/derive_bodies/enum_eq.ax` (see Finding 1), outside
  `_workspaces/baseline-failures.txt`.
- Separate smoke: `TOTAL 58 PASS 53 FAIL 0 SKIP 5 XFAIL 0`, exit 0.
- `python3 tools/archcheck.py`: 511 files scanned, 0 violations.
- `harness_check.py`: `HARNESS OK` (only the pre-existing optional-hook warning).
- `python3 tools/memgate.py --corpus small --compiler build/axiomc2`:
  `MEMGATE PASS (5 workload(s))`, milestone M2, platform linux-x86_64.

### Targeted and adversarial evidence

- With the snapshot compiler, `read_only_writes`, `match_view/change_through_view`,
  `closure_in_default_err`, and `enum_eq` together gave `TOTAL 11 PASS 9 FAIL 2
  SKIP 0`, `WEAK-NATIVE 0`. All new/changed read-only-write tests passed in
  interp, native, and native-O1 where applicable. The two failures were
  `enum_eq` (Finding 1) and the known T558v item below.
- Additional receiver probes (temporary files, not added to the tree) were all
  rejected with `AX_TYPE_ASSIGN_IMMUTABLE`: immutable parameter field, immutable
  pattern binding, `view<mut_view<K>>` field, and closure capture of an immutable
  parameter field. Compound assignment through a `view`, an immutable binding,
  and a closure capture was likewise rejected.
- Additional guard probes were all rejected with `AX_CAP_CONFLICT_MUT`: binding
  used only inside a `for` arm, guard write through a closure defined in the
  guard, and binding used only by a nested match in the arm.
- A valid counterpart probe (receiver through `mut_view`; guard writing a
  disjoint field) printed `ok` and exited 42 in both interp and native.
- Mutation proof: the HEAD compiler from the compiler cache
  (`axiomc2_O1_d8b373869d5ee6d6`, sha256 `b0b0e1c9...`, whose recorded inputs for
  the four changed compiler files match HEAD) fails the new guard UI test with
  all nine expected diagnostics missing, fails the receiver UI/help tests, and
  reports the old `AX_CAP_CONFLICT_MUT` codes in `change_through_view.ax`. The
  snapshot compiler passes those tests, so the new UI tests are live.
- Native-evidence mutation: changing `recv27` to `recv28` in the snapshot copy
  of `valid_counterparts.ax` made interp, native, and native-O1 all FAIL on
  exact stdout; restoring the file was byte-identical (`cmp` exit 0).
- Pointer-binding audit: the new `sink` binding is annotated `*mut DiagSink`;
  other new pointer values are pinned by typed function returns or explicit
  pointer casts. No new binding has the unpinned `let x = unsafe { (*e).field }`
  shape from the axiom0 lesson.

### Known pre-existing failure, not a T588a regression

`ui/trait_default_own/closure_in_default_err.ax` still misses
`AX_MOVE_USE_AFTER_MOVE` at line 16 with both the snapshot compiler and the HEAD
compiler above. This is the already-open T558v item and is not counted against
T588a. It was not selected by this taskgate run.

### Finding 1 — taskgate regression outside the baseline

`mir/derive_bodies/enum_eq.ax [mir]` fails with the snapshot compiler:
`enum_eq.mir output differs at byte 1071 (expected 3896 bytes, got 4076 bytes)`.
The same test passes with the HEAD compiler above, so this is caused by the
T588a change set, not pre-existing. The MIR now materializes view holders for
the derived enum payloads (`_17`/`_18`, `_23`/`_24`) and reads through them,
shifting locals and type ids. That may be a legitimate consequence of the new
guard-holder lowering, but the golden was not updated (it is outside the task
paths) and the acceptance criterion requires failing ids to stay within
`_workspaces/baseline-failures.txt`. The architect needs to extend paths for the
golden (after confirming the new MIR is intended) or the implementation needs
to avoid changing this no-guard derived body; then re-gate.

## Round 1

Re-gate after the architect extended paths to `tests/mir/derive_bodies` and the
implementation blessed the `enum_eq.mir` golden. Report ends with
`STATUS: COMPLETE round=1`; `taskctl.py changes T588a` exits 0 and stages the
report, this QA file, and the 12 files listed in the report.

- Golden diff reviewed line by line: only the new shared-view holder locals
  (`_17`/`_18`, `_23`/`_24`, type#71/#72), guard reads through them
  (`copy (*_17) == copy (*_23)`, `copy (*_18) == copy (*_24)`), and local
  renumbering. No other MIR change. This matches the intended guard-holder
  lowering for the derived enum `eq` guard.
- Full taskgate in `build-snap-T588a` (`python3 -j 2`, compiler
  `build/axiomc2`, `--exclude-requires axiom0-internal`): exit 0. Planned 586
  ids (own 26, affected 538, smoke 33); `TOTAL 1030 PASS 930 FAIL 0 SKIP 100
  XFAIL 0`, own 28/28 PASS, smoke part 56/56 PASS, `BASELINE OK`, failing ids
  none, WEAK-NATIVE 0 in the task's own/changed tests.
- Memgate (inside taskgate): `MEMGATE PASS (5 workload(s))`, milestone M2,
  platform linux-x86_64.
- `python3 tools/archcheck.py`: 511 files scanned, 0 violations.
  `harness_check.py`: `HARNESS OK` (only the pre-existing optional-hook
  warning).
- Targeted re-check: `enum_eq` PASS; `closure_in_default_err` still fails with
  the missing `AX_MOVE_USE_AFTER_MOVE` at line 16, the known pre-existing
  T558v item already shown in round 0 to fail identically with the HEAD
  compiler. It is not selected by this taskgate and is not counted against
  T588a.
- Mutation proof: changing expected `recv27` to `recv28` in the snapshot copy
  of `valid_counterparts.ax` made interp, native, and native-O1 all FAIL
  (`TOTAL 3 PASS 0 FAIL 3`); restoring the file was byte-identical
  (`cmp` exit 0).

## Files changed

- _workspaces/reports/T588a-qa.md

VERDICT: PASS round=1
