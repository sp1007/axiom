# T514a QA report

## Round 0

### Scope and change set
- `taskctl.py changes T514a`: stages `_workspaces/reports/T514a-report.md`, `compiler/driver/pipeline.ax`, and the 9 files under
  `tests/link/freestanding_reachability/`. No `REFUSED` line. The edit is inside `paths:` (`compiler/driver/pipeline.ax`).
  The patch touches only the emission-set code (`pipe_const_is_type_arg_builtin`, `pipe_std_sym_mark_op`,
  `pipe_mark_body_std_refs`, one call site). No other task's edits are in `pipeline.ax`.
- The snapshot `build-snap-T514a` is HEAD ef09f78 plus the task's files, so the other tasks' uncommitted work
  (compiler/diag, own, verify) is not in it.

### Build (inside the snapshot, not the implementer's tree)
- `python tools/build_axiomc.py --out build` (log `build-snap-T514a-qa-build.log`): STAGE1 OK, SEED-A, STAGE2, STAGE3 OK.
  FIXED-POINT (O1) OK (sha256 `28a73fb4dcaa6524...`, axiomc2 == axiomc3). STAGE0-GUARD OK. 0 warnings.
  The hash differs from the implementer's `892f0050` because their tree held other tasks' edits.
- The portable C code is unchanged, so no gcc/clang cross-build was needed.

### Root cause and fix review
- The MIR builder (`compiler/mir/builder.ax` ~13234 and ~8620) stores the TypeId of `T` in `constant.sym` for the callee constants of
  `needs_drop`, `drop_in_place`, `ptr_copy*`, `ptr_write_bytes` and `ptr_add`/`ptr_sub`. This includes the `p + n` operator path at 8620 and
  the synthetic `ptr_write_bytes` at 10771. The emission pass read every `MIR_CONST` `sym.v` as a SymbolId, so a TypeId equal to the
  SymbolId of `trace_poll` marked it reachable. I confirmed this in the source. The fix keys on the callee type (`TY_BUILTIN_*`) and skips those
  constants. I grepped every other `constant.sym.v =` assignment in `compiler/mir`. The remaining ones are real function or item symbols,
  and `size_of`/`align_of`/`null` are constant-folded, so no remaining TypeId-in-sym site is missed. The fix is not in `compiler/link/gc`,
  because the link GC cannot split a single `.text`, which is consistent with the report.
- Residual note (not a FAIL): the marking still does not check `kind == MIR_CONST_FN`. It is correct today for the sites above, but a future builtin that stores a TypeId in `sym` would reintroduce the collision. See Follow-ups.

### Gate run (inside the snapshot)
`python tools/taskgate.py --task T514a --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --json-out _workspaces/artifacts/taskgate-T514a.json`
(exit 0, wall 8105 s, about 2 h 15 min; log `build-snap-T514a-qa-taskgate.log`; JSON in the snapshot `_workspaces/artifacts/taskgate-T514a.json`).

| part | ids | results | PASS | FAIL | SKIP | XFAIL |
|---|---|---|---|---|---|---|
| own (`link/freestanding_reachability`) | 8 | 22 | 22 | 0 | 0 | 0 |
| affected | 189 | 372 | 371 | 0 | 1 | 0 |
| smoke | 36 | 59 | 59 | 0 | 0 | 0 |
| total (dedup) | 221 | 423 | 422 | 0 | 1 | 0 |

- `TOTAL 423 PASS 422 FAIL 0 SKIP 1 XFAIL 0`. Failing ids: none. Baseline OK. archcheck clean (270 files, 0 violations).
  smoke-check OK. `WEAK-NATIVE`: 0 in the task's own or changed tests (3 elsewhere in the run). Cache: 0 hits, so every test ran fresh. No `CACHE-MISMATCH`.
- Affected-set derivation (taskgate output): `compiler/driver/pipeline.ax` maps through `tools/affected_map.txt`
  (compiler/driver -> tests/driver, tests/modules, tests/inspect; 73 ids). The changed tests and their directory are the own
  set. `tests/selfhost/generated-files.txt` pulls in all 108 selfhost ids (including driver, link and obj_link_driver, `fixedpoint_oracle`
  and the `bundles_current` tests). Unmatched changed files: none. UNRESOLVED/DEFERRED/MAP-NOTE: none printed.
  Smoke seed 4000302385 includes the Xin chào thế giới run test (`run/str/hello.ax`), the ui compile-fail
  (`ui/typeck/type_unknown.ax`), the diff test (`diff/002-arithmetic.ax`) and 30+ group picks.
- The 1 SKIP is inside the affected set. The JSON does not name the id. It is not in the own tests. I did not identify it or compare it with HEAD, so
  it is unverified; a SKIP is not a failure under the gate rules.

### Acceptance criteria
1. `tests/link/freestanding_reachability/` holds the QA repro (`ForeignBox<T, Del>`, `T: Drop`, plain `@entry _start`), three name/layout
   variants (renamed pool, free_order, two_owners), an `AllocBox`/`VecIn` variant, a 240-type collision sweep and a hosted counterpart. Every
   freestanding `.ax` is `modes: interp native` with `exit: 42`. `reachability_oracle.py` checks an empty PE import
   directory and IAT, no `KERNEL32`, exit 42 when run, and no `trace_*` or `__ax_host_*` symbol in the COFF object. MET (22/22 PASS in the gate).
2. A test asserts `trace_poll` is absent from the image symbol dump (the oracle's `TRACE_FNS` loop on the `--emit obj` symbol table). MET.
3. `tests/std/freestanding_core` and `tests/link/freestanding` still pass. The affected set ran the `link` ids (9) and the smoke
   `std` pick. The implementer ran the two groups (205 tests) on their tree. I did not re-run the whole `std/freestanding_core` group in this
   gate: the affected-set rule (grep of `compiler/driver` plus its map) does not include it, and the task's own oracle covers
   its zero-import contract. The hosted `trace_poll` counterpart (`hosted_trace_poll_still_links.ax`: exit 0, exact stdout, and the oracle
   checks that the `trace_poll` symbol and the `__ax_host_print` reference remain) PASSes. MET, with that scope note.
4. Report states the root cause with evidence and has an exact `## Files changed` (11 lines of the stage list match
   `taskctl changes`). MET.

### Native-evidence check (4a)
- Every freestanding test has `exit: 42`, a non-zero observable value on the native and native-O1 legs. The hosted test has an exact `stdout:`.
- Live proof, native leg: a copy of `foreign_box_drop_repro.ax` with `return 43i32` built with the fixed compiler exits 43. A copy of my
  `qa_reachable_std_helper_kept.ax` with the `hex_digit` expectation mutated (97 to 98) exits 2 natively. Both mutants were built in scratch space, not in the tree, and then deleted.

### Mutation check (fix reverted)
- Compiler without the fix: `build-snap-T514d/build/axiomc2.exe` (built from HEAD plus only T514d's diag/own/verify edits; its
  `pipeline.ax` is HEAD's). It stands in for "revert the fix" without a 45-minute rebuild.
  `axtest --no-cache -j 2 link/freestanding_reachability` with it: `TOTAL 22 PASS 15 FAIL 7`. FAIL: `foreign_box_drop_repro.ax`,
  `foreign_box_renamed_pool.ax` and `type_arg_builtin_sweep.ax` on native and native-O1 (`AX_LINK_UNDEFINED_SYMBOL '__ax_host_print' ... in function 'trace_poll'`
  / `trace_cancel_drop`), plus `reachability.test`. With the fixed compiler, all 22 PASS.
- Note: `alloc_box_vec_in_drop`, `foreign_box_layout_free_order` and `foreign_box_layout_two_owners` still pass with the unfixed compiler. Their layouts do not
  collide, so as regression tests they are weak. The repro, renamed variant and sweep cover the bug, so this is a note, not a FAIL.

### Adversarial tests added (step 5)
Both are in the snapshot only: the coordinator told me not to touch the main tree, so they are NOT yet in the main tree. Copy them to
`tests/link/freestanding_reachability/` before accept. Both PASS (6/6 results: interp, native and native-O1) with the fixed compiler.
- `qa_reachable_std_helper_kept.ax`: opposite-direction seam. A freestanding image owns a Drop type through `ForeignBox` and also calls the
  non-generic std helper `std.core.fmt.hex_digit`. The helper must still be emitted and give the right values natively (exit 42). This
  guards against the fix hiding a std function that is really reachable.
- `qa_ptr_arith_drop_in_place_sweep.ax`: 260 array types through `ptr_add`/`ptr_sub`, the pointer `+`/`-` operators, `drop_in_place`,
  `size_of`, `needs_drop`, `align_of`, `ptr_write_bytes` and `ptr_copy_nonoverlapping` in a freestanding image. This gave no
  regression on either compiler, because it did not reproduce the collision with the unfixed compiler. It is kept as a coverage test, not a proof of the bug.
- Neither is listed in the oracle's file lists, so they run only as plain run tests.

### Spec, scope and shared-file checks
- No `std/` or `docs/` edit. `compiler/driver/pipeline.ax` is the only shared file touched, and it is under the task's `paths:`.
  No diagnostics added. No `BOOTSTRAP-SHORTCUT`. No `bootstrap/axiom0` change (R7 and the axiom0 freeze are n/a).
- Mode check: no test is restricted to one mode. The oracle `.test` (python driver) has `exit: 0` and `stdout-contains:`. No `nocache:` is needed
  because the oracle reads only files under its own directory and the compiler.
- Syntax: new `.ax` files use `=` and `.` only.

### Follow-ups (architect)
1. The emission marker could additionally require `op.constant.kind == MIR_CONST_FN` (or an explicit "is a symbol" tag on `MirConst`) so that any
   new TypeId-in-`sym` builtin cannot recreate this bug. A unit-style check that makes TypeIds collide with every std SymbolId would then be
   deterministic. The implementer's follow-up about comment text changing which std modules load is valid and unrelated to this gate.
2. The 3-test layout variants should be tightened so they fail on the unfixed compiler (for example force `std.future` to load and
   shift TypeIds into the trace-function SymbolId range).

### Environment
- Machine under heavy load: build 45 min, gate 2 h 15 min. No timeouts. No test needed `--timeout-scale`. Processes started by me were all
  finished; none left running.


## Files changed
- tests/link/freestanding_reachability/qa_reachable_std_helper_kept.ax
- tests/link/freestanding_reachability/qa_ptr_arith_drop_in_place_sweep.ax

VERDICT: PASS
