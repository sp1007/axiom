# T588b QA

## Round 0

Gate run independently in `build-snap-T588b` on Linux with `python3 -j 2`. The
implementation report ends with `STATUS: COMPLETE round=0`;
`taskctl.py changes T588b` exits 0 and stages exactly the report plus the 12
files listed there. No implementation file was edited by QA; adversarial probes
were temporary files inside the snapshot and were removed after the run.

### Build and gate evidence

- `AXIOM_AVAILABLE_RAM_MB=8192 python3 tools/build_axiomc.py --stage 3`:
  `FIXED-POINT (O1) OK`, sha256
  `0ec1e02c582b9a3eba2470e05b17aec2aac94bc9eff2fe96a15a5cf6e4b96cd6`,
  8,015,224 bytes, peak about 859 MB per stage. Linux uses the seed chain, so
  there is no local `STAGE0-GUARD` leg.
- `AXIOM_AVAILABLE_RAM_MB=2048 python3 tools/taskgate.py --task T588b
  --compiler build/axiomc2 --build-dir build
  --exclude-requires axiom0-internal -j 2 --json-out
  _workspaces/artifacts/taskgate-T588b.json`: exit 0. Planned 718 ids (own 8,
  affected 689, smoke 33, deduplicated); `TOTAL 1212 PASS 1108 FAIL 0 SKIP 104
  XFAIL 0`, own 14/14 PASS, smoke part 54/54 PASS, `BASELINE OK`, failing ids
  none, WEAK-NATIVE 0 in the task's own/changed tests.
- Targeted `enum_drop` with `--no-cache`: `TOTAL 17 PASS 17 FAIL 0 SKIP 0`,
  `WEAK-NATIVE 0`.
- Separate smoke: `TOTAL 59 PASS 54 FAIL 0 SKIP 5 XFAIL 0`, exit 0.
- `python3 tools/archcheck.py`: 511 files scanned, 0 violations.
  `harness_check.py`: `HARNESS OK` (only the pre-existing optional-hook
  warning).
- `python3 tools/memgate.py --corpus small --compiler build/axiomc2`:
  `MEMGATE PASS (5 workload(s))`, milestone M2, platform linux-x86_64 (also
  PASS inside taskgate).
- Windows cross-builds from the snapshot compiler: `tests/run/enum_drop/basic.ax`
  and `tests/run/enum_drop/unwind.ax` with `--panic unwind` both produced
  PE32+ x86-64 executables. The native unwind leg itself remains for Windows
  CI, as the report states; the interp unwind leg passes here.

### Targeted and adversarial evidence

- The committed tests cover scope end, unit variant, Copy payload binding,
  early return, assignment, array, struct field, payload of another enum,
  generic enum (droppable and unit), closure capture, `drop_in_place` direct
  and through a generic, `Box`, `Vec`, async cancellation/completion, and
  `--panic unwind`, with exact stdout proving destructor-before-payload and
  exactly-once drop in interp, native, and native-O1 where applicable.
- Additional temporary valid probe (exact stdout, interp/native/native-O1,
  3/3 PASS): two-payload variant order with the destructor reading the payload
  through `match view(self)`; `match view(e)` leaving the enum whole;
  conditional move on both branches; loop `continue` and fall-through;
  tuple, `Option<E>`, and `Result<E, i64>` containers; moving the whole enum
  out of a struct field while the sibling field still drops; closure called
  and closure never called; temporary and returned values; generic enum
  wrapping the enum; array-element assignment dropping the old element first.
  Every value dropped exactly once, destructor before payload.
- Additional temporary UI probes (8/8 PASS), each refused with
  `AX_MOVE_OUT_OF_PLACE`: payload moved out by `while let`, nested
  `Option.Some(E.A(g))`, tuple pattern, struct-field scrutinee, generic
  `GE<Guard>`, guarded arm, closure body, and destructuring a struct payload
  (`P.A(Pair { g, x })`).
- Mutation proof (acceptance criterion): the HEAD compiler from the compiler
  cache (`axiomc2_O1_f17e1d09b02dc3ea`, whose recorded inputs for the four
  changed compiler files match HEAD) fails the new tests exactly as expected
  with the destructor call absent: `TOTAL 28 PASS 4 FAIL 24`, including all
  run legs missing the `E`/`GE` destructor lines, `needs_drop` answering 0,
  and the three committed move-payload UI tests missing
  `AX_MOVE_OUT_OF_PLACE`. The snapshot compiler passes the same set.
- Native-evidence mutation: changing the expected `scope\nE\nG1` to
  `scope\nX\nG1` in the snapshot copy of `basic.ax` made interp, native, and
  native-O1 all FAIL on exact stdout (`TOTAL 3 PASS 0 FAIL 3`); restoring the
  file was byte-identical (`cmp` exit 0) and the test passed again 3/3.
- Pointer-binding audit: the new `t` and `def` bindings in `compiler/own`
  are annotated (`*mut AxType`, `*const HirItem`); the two new `def` bindings
  in `compiler/mir/drop.ax` repeat the existing same-file
  `let def = unsafe { (*t).def };` pattern that axiom0 already compiles, and
  other new pointer values come from typed function returns. No new binding
  has the unpinned nested-deref shape from the axiom0 lesson.

No findings. The only unproven leg is native `--panic unwind` execution,
which needs Windows; the test is interp here and the Windows PE cross-builds.

## Files changed

- _workspaces/reports/T588b-qa.md

VERDICT: PASS round=0
