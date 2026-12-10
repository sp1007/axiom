# T514m QA — nested closure re-capture miscompile

## Round 0

Gate run in `build-snap-T514m` (HEAD `51947b91` + the T514m change set). Compiler under test:
`build-snap-T514m/build/axiomc2.exe`, sha256 `9a440f93a8144d174fc3b4613f79430da58ea412c1484fda2d1a809fedf0c818`.
HEAD reference compiler: `_workspaces/artifacts/compiler-cache/axiomc2_O1_1801cc2f2714b253.exe`. Its
`inputs.json` matches `git show HEAD:<path>` sha256 for all 301 inputs (0 mismatches).

### 1. Change set / scope
- `taskctl.py changes T514m`: 13 files staged and no `REFUSED` line.
  - Source: `compiler/mir/builder.ax` (+38), `compiler/own/cap.ax` (-90), `compiler/own/init.ax` (-19 / +4).
  - `compiler/types/typeck.ax` is untouched. The report explains why: `scan_expr_captures` already propagates
    nested `in_mut` / `in_move`. I verified this behaviourally below: outer mode from a nested write gives 11, and a
    nested move makes the outer capture a move.
- No shared-file edits, no `bootstrap/axiom0` edits, no new diagnostics. No `BOOTSTRAP-SHORTCUT`.
- Workarounds are gone.
  - `grep -rn "cap_ref_is_reborrow\|cap_ref_is_mut_recapture" compiler/` finds nothing.
  - `FastCapCtx.deref_proj`, its heap allocation and its free are removed. The two remaining `deref_proj` hits in
    `builder.ax:13372/18403` are unrelated pre-existing locals.
  - `rv_ref_prov` (`init.ax:2156`) is back to the generic form: deref → source provenance; static/tls/const → 0;
    otherwise local. It has no `dest_l` parameter and no same-type special case.
- The checker reaches its verdicts through the generic reborrow path:
  - `cap_fast_visit_stmt` handles `MIR_RVALUE_REF` with a `(*_v)` place;
  - provenance goes through `rv_place_has_deref`.
- The new builder helper `mb_capture_source_is_view_param` is restricted correctly. It matches only when the
  source local is `view<T>` / `mut_view<T>` and `T` is the captured variable's value type. I reviewed the
  false-positive cases and none match:
  - a user `view<T>` local captured by copy: pointee `T` ≠ `view<T>`;
  - a user `view<T>` local captured by view: `cty` = `view<view<T>>`, so the value type is `view<T>` ≠ `T`.

  The runtime cases are exercised by `field_and_view_param_recapture.ax` (`vs` local) and
  `qa_view_param_nested.ax`.

### 2. Build / fixed point
`python tools/build_axiomc.py --root . --out build` in the snapshot (log: `build-snap-T514m-qa-build.log`):
- `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 9a440f93… [seeded B==C]`
- `STAGE0-GUARD OK: … 6 smoke program(s) (O1, incl. Xin chào thế giới)`
- `BUILD-AXIOMC OK`
- 0 `warning` lines in the build log.

The sha matches the implementer's report.

### 3. Taskgate (affected + own + smoke + archcheck)
Command, run inside the snapshot:

`python tools/taskgate.py --task T514m --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --no-cache --json-out _workspaces/artifacts/taskgate-T514m.json --extra selfhost/own_mir_verify/{bundles_current.test,qa_own_mir_diff_interp.ax,qa_own_mir_diff_native.ax} selfhost/types/{bundles_current.test,qa_types_exhaust.ax,qa_types_layout.ax}`

The full log is in `build-snap-T514m-qa-taskgate.log`.

| part | ids | results | PASS | FAIL | SKIP | XFAIL |
|---|---|---|---|---|---|---|
| own | 20 | 53 | 53 | 0 | 0 | 0 |
| affected | 608 | 1086 | 1084 | 0 | 2 | 0 |
| smoke | 36 | 59 | 59 | 0 | 0 | 0 |
| **total (dedup)** | 647 | 1155 | 1153 | 0 | 2 | 0 |

- `TASKGATE T514m exit=0`
  - BASELINE OK, failing ids: none.
  - The 2 SKIPs are `requires axiom0-internal`: `mir/build/ice_unhandled.test` and `selfhost/drop/drop_oracle.test`.
- `archcheck: 270 files scanned, 0 violations`; smoke-check OK.
- WEAK-NATIVE: 0 in the task's own and changed tests. The 31 elsewhere in the run are pre-existing.
- UNMATCHED: none. UNRESOLVED: none. Cache: `--no-cache`, mismatch none.
- Affected-set derivation comes from `tools/affected_map.txt`:
  - `compiler/mir` → tests/mir, tests/verify, tests/run/closure, tests/conformance/p13/e13_1_unsafe_ffi_addr,
    selfhost/mir, selfhost/drop, …
  - `compiler/own` → tests/ui/own, tests/run/own, tests/ui/cap*, tests/run/cap*, tests/ui/closure,
    tests/run/closure, tests/ui/cap_return_view_closure, tests/run/cap_return_view_closure,
    tests/conformance/adversarial, selfhost/own, selfhost/cap.

  I added selfhost `own_mir_verify` and `types` through `--extra`, as the gate request asked.
- Requested groups, counted as passing ids from the log:

| Group | Passing ids |
|---|---|
| run/closure | 9 |
| ui/closure | 8 |
| ui/cap* | 87, including all 15 `cap_return_view_closure/qagate_*` and `qagate_r1_*` |
| run/cap* | 11 |
| ui/own | 11 |
| run/own | 3 |
| verify | 29 |
| mir | 162 |
| selfhost/mir | 3 |
| selfhost/own | 2 |
| selfhost/own_mir_verify | 3 |
| selfhost/cap | 2 |
| selfhost/types | 3 |

  The selfhost groups include each group's `bundles_current`.
- Smoke draw (seed 60786439) always includes `run/str/hello.ax` (Xin chào thế giới), `ui/typeck/type_unknown.ax`
  (compile-fail) and `diff/002-arithmetic.ax` (interp vs native).
- Guard tests are unchanged: `git diff --stat HEAD -- tests/ui/cap_return_view_closure tests/run/cap_return_view_closure tests/ui/closure tests/run/closure`
  is empty.

After the taskgate plan was fixed I added two ui tests to the snapshot. I then re-ran the whole task directory:
`python tools/axtest.py --compiler build/axiomc2.exe --filter closure_nested_capture --no-cache -j 2` →
`TOTAL 42 PASS 42 FAIL 0`, `WEAK-NATIVE 0`.

### 4. Repros and acceptance tests in 3 modes (exit codes; new = gated compiler, HEAD = reference)
The compiler used for this table is seed stage A of the build. It is byte-identical to the gated `axiomc2.exe`
(same sha256 `9a440f93…`). Each test ran with `run --interp`, `build -O0` + run, and `build -O1` + run. For every
row, the stdout was byte-identical across the 3 modes.

| test | new interp/O0/O1 | HEAD interp/O0/O1 |
|---|---|---|
| nested_view_struct_fields (43 case) | 43/43/43 | 128/200/208 (garbage) |
| nested_mut_recapture_write (12 case) | 12/12/12 | 0/0/0 |
| outer_mode_from_nested_write (11 case) | 11/11/11 | 1/1/1 |
| nested_copy_of_mut_capture (`copy (*_v)`, 47) | 47/47/47 | 165/181/229 |
| three_levels_view_and_mut (stdout + 22) | 22/22/22 | 1/1/1 |
| field_and_view_param_recapture (77) | 77/77/77 | 1/1/1 |
| nested_move_makes_outer_move (43) | 43/43/43 | 43/43/43 |
| qa_three_levels_rw (42) | 42/42/42 | segfault 139 |
| qa_fields_and_arrays (55) | 55/55/55 | segfault 139 |
| qa_nested_move_mixed (42) | 42/42/42 | 190/198/206 |
| qa_nested_in_loop (stdout + 20) | 20/20/20 | compile error AX_MOVE_USE_AFTER_MOVE |
| qa_view_param_nested (61) | 61/61/61 | 1/1/1 |
| qa_o1_nested_fold (stdout `7 14 21 28 35`, 35) | 35/35/35 | 0/0/0 |

The native-O1 stdout bytes were checked with `od -c`:
- `three_levels_view_and_mut`: `l1=2\nl2=102\nl3=102\nafter=102\nmain=102\n`
- `qa_nested_in_loop`: `k=1 t=1\n…k=4 t=10\nouter=10\n`
- `qa_o1_nested_fold`: `7 14 21 28 35\n`

The MIR golden `recapture_operand_mir.mir` pins `_3 = &mut (*_1)`, `_3 = &(*_1)` and `aggregate(.., copy (*_1))`.
None of `&_1`, `&mut _1` or `copy _1` appears at a nested construction site. The golden passes.

### 4a. Native evidence / mutation
Every touched run test has an exact non-zero `exit:`, and some also have an exact `stdout:`. WEAK-NATIVE is 0 for
them.

Mutation check, in the snapshot only: `tests/run/closure_nested_capture/nested_mut_recapture_write.ax` changed from
`// exit: 12` to `// exit: 13`, then `python tools/axtest.py --compiler <A=axiomc2> --filter closure_nested_capture/nested_mut_recapture_write --no-cache -j 1`.

Result: FAIL in `[interp]`, `[native]` and `[native-O1]`, each with "exit code 12, expected 13"
(`TOTAL 3 PASS 0 FAIL 3`). I then restored the file and confirmed with `git diff --stat` and `head` that it reads
`// exit: 12` again.

### 5. Hosted programs without nested captures: identical to HEAD
I sampled 23 programs from `tests/run`:
- 4 from `run/closure`;
- 18 drawn at random (seed 514) from the 556 plain run tests;
- `closure_generic_infer/multi_type_calls.ax` (Xin chào).

Each program was built at -O0 and -O1 with HEAD and with the new compiler. I then compared:
- the sha256 of the `.exe`;
- the exit code, stdout and stderr when run.

Result: `TOTAL programs=23 exe-same=46/46 out-same=46/46`. The executables are byte-identical, including the
panicking programs (exit 101) and nonzero-exit programs (136, 195). Script:
`C:\Users\sp\AppData\Local\Temp\claude\s\455583288404\scratchpad\cmpheads.py`.

### 6. Adversarial tests added
Run tests (interp / native / native-O1, exact values):
- `qa_three_levels_rw.ax`: three levels, each reading and writing the capture of a capture. The order of the
  writes is observable (x = 142, result 42).
- `qa_fields_and_arrays.ax`: nested re-captures of an array, of struct fields, and of an array field inside a
  struct, read and written.
- `qa_nested_move_mixed.ax`: a nested move of a non-Copy owner, together with a nested `copy (*_v)` of a
  mut_view-captured Copy variable.
- `qa_nested_in_loop.ax`: a nested closure created and called on every iteration of a loop inside the enclosing
  closure, with exact stdout.
- `qa_view_param_nested.ax`: covers three cases.
  - A `mut_view<S>` parameter read at two levels. HEAD gave 67 instead of 46.
  - A `view<S>` parameter read at three levels.
  - An owner written by a nested closure through `mut_view` call arguments.
- `qa_o1_nested_fold.ax`: values written only through a nested closure, read back across a loop. This checks that
  O1 neither folds nor forwards a stale value.

UI tests (unchanged verdict vs HEAD; they prove the generic reborrow path still conflicts):
- `qa_nested_shared_recapture_conflict_mut.ax`: inside `outer`, `mut_view(s)` while the nested shared re-capture
  `&(*_v)` is still to be called gives `AX_CAP_CONFLICT_MUT`.
- `qa_nested_view_result_conflict_mut.ax`: a view returned through a nested `&(*_v)` re-capture keeps the caller's
  provenance, so `mut_view(s)` while it is live gives `AX_CAP_CONFLICT_MUT`.

### Findings
None against T514m. Every acceptance criterion is met.

### Follow-ups (pre-existing, not caused by T514m; same verdict at HEAD; for axiom-architect)
1. **Writing through a closure-captured `mut_view` parameter fails MIR verification.** The program
   `fn bump(p: mut_view<S>) -> u32 { let mut c = || { p.y = p.y + p.x }; c(); p.y }` is rejected with
   `AX_VERIFY_TYPE_MISMATCH: mutable borrow of immutable local in MIR`. The same happens for a `let p = mut_view(s)`
   local that is captured and written.
   - This is not specific to nesting: the single-level case fails at HEAD too.
   - It is a false rejection, most likely the closure capture of an immutable `mut_view` binding by `&mut`. It needs
     a fix task (MIR builder / capture mode for writes through a view-typed binding).
   - Repros: `C:\Users\sp\AppData\Local\Temp\claude\s\455583288404\scratchpad\v\vp1.ax` (single level) and
     `vp4.ax` (local).
2. **A closure holding `mut_view(s)` conflicts with a later `mut_view(s)` after its last use.**
   `let mut inner = || -> u32 { bump(mut_view(s)) }; let r = inner() + bump(mut_view(s))` is rejected with
   `AX_CAP_CONFLICT_MUT`, both top-level and nested.
   - This is the same family as the note in the implementer's report.
   - It is probably the closure-liveness issue: T514o covers loops only, so check whether it covers straight-line
     last use.
   - Repro: `C:\Users\sp\AppData\Local\Temp\claude\s\455583288404\scratchpad\v\vp7.ax`.
3. **A write of the owner while a view-capturing closure is live is accepted.**
   `let inner = || -> u32 { s.y }; s.y = 7u32; inner()` is accepted and returns 7, both top-level and inside a nested
   re-capture.
   - T514h (owner access while a capability is live) is the scope for this.
   - Its acceptance should include the nested variant: `outer` captures `s`, nested `inner` reads `s.y`, then
     `outer` assigns `s.y`.
4. `qa_nested_in_loop.ax` deliberately avoids a `mut_view`-capturing closure declared in a loop body, which is the
   T514o false positive. T514o's "nested-closure-in-loop variant" should cover the writing form:
   `while … { let mut add = || { total = total + k }; add() }` inside an enclosing closure.

## Files changed
- tests/run/closure_nested_capture/qa_three_levels_rw.ax
- tests/run/closure_nested_capture/qa_fields_and_arrays.ax
- tests/run/closure_nested_capture/qa_nested_move_mixed.ax
- tests/run/closure_nested_capture/qa_nested_in_loop.ax
- tests/run/closure_nested_capture/qa_view_param_nested.ax
- tests/run/closure_nested_capture/qa_o1_nested_fold.ax
- tests/ui/closure_nested_capture/qa_nested_shared_recapture_conflict_mut.ax
- tests/ui/closure_nested_capture/qa_nested_view_result_conflict_mut.ax

VERDICT: PASS round=0
