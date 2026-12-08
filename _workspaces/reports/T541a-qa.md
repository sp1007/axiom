# T541a QA report

## Round 0

Task: restore the canonical `X$drop` / `X$drop$N` symbols for user Drop impls (T541 had suffixed them with `_<symbol id>`).
The gate ran entirely inside `build-snap-T541a/` (HEAD afe88fb0 + the task change set).

### Checks and evidence

1. **Change set.** `taskctl.py changes T541a` stages `baseline-failures.txt`, `T541a-report.md`, `compiler/mir/builder.ax`,
   `drop_symbols_check.py` and `drop_vs_extern_method.ax`. The only REFUSED line came from my own added test
   `qa_t541a_drop_with_extern_named_methods.ax`, which is listed under `## Files changed` below. No other task's paths are
   touched. The scope (`builder.ax` only, no `compiler/types`, no `bootstrap/axiom0`) matches the task. The snapshot
   `builder.ax` is byte-identical to the main-tree file.
2. **Build.** `python tools/build_axiomc.py --out build` inside the snapshot (log `_workspaces/artifacts/T541a-qa-build.log`):
   `STAGE1 OK`, `SEED-A (O1) OK`, `STAGE2 (O1) OK`, `STAGE3 (O1) OK`,
   `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 0959c97605049605...`, `STAGE0-GUARD OK` (6 programs,
   including Xin chào thế giới). The fixed point recompiles the whole compiler with the changed `builder.ax`. No warnings.
3. **Code review of the fix** (`compiler/mir/builder.ax`, `mb_name_is_compiler_mangled`, `mb_dedup_mono_names`). A name
   containing `$` is compiler-mangled and is excluded from the "every impl member" rename of T541. Neither a user identifier
   nor an `extern` import can contain `$`, so `has_ext` (extern clash) and the duplicate count (`cnt >= 2`) still rename
   what they must. The T541 behaviour (methods `bind` / `shutdown` renamed away from the imports) is preserved:
   `link/extern_method_name_clash` passes natively in O0 and O1.
4. **Targeted run** (`axtest.py --compiler build/axiomc2.exe -j 2 --no-cache run/mangle link/extern_method_name_clash
   selfhost/stage1/stage1_bootstrap`): `TOTAL 21 PASS 21 FAIL 0`. This includes `run/mangle/drop_symbols.test` (prints
   `DROP-SYMBOLS OK`) and `selfhost/stage1/stage1_bootstrap.test`, the two ids this task removed from
   `_workspaces/baseline-failures.txt`. Both now pass.
5. **Native-evidence check (step 4a).**
   - `drop_symbols.test` reads the symbol table of the object, so it observes the real native output.
     Mutation in the snapshot only: `["Gate$drop"]` changed to `["Gate$dropX"]` in `drop_symbols_check.py` made
     `run/mangle/drop_symbols.test` FAIL (exit code 1). Restored and diffed against the main tree.
   - My new test `qa_t541a_drop_with_extern_named_methods.ax` is native-only (direct FFI, ADR-0002) and compares exact
     stdout. Mutation: `sed -i 's/stdout: D5/stdout: D9/'` made both `[native]` and `[native-O1]` FAIL with
     "stdout differs at byte 1". Restored.
   - The existing run tests in `run/mangle` compare an exact `stdout:` in interp, native and native-O1.
6. **Regression check against HEAD.** With the cached HEAD compiler (`axiomc2_O1_471d7eac9a846417.exe`),
   `run/mangle/drop_symbols.test` FAILs, so the repro test detects the regression. My added run test passes with HEAD too
   (only the symbol name differs there, not the runtime behaviour). It adds runtime coverage of Drop plus extern-named
   methods, not regression coverage. `drop_symbols.test` is the regression guard.
7. **Smoke set** (`axtest.py --smoke -j 2 --exclude-requires axiom0-internal`): `TOTAL 58 PASS 58 FAIL 0 SKIP 0 XFAIL 0`,
   33 picks. Always-included: `run/str/hello.ax`, `diff/opt/const_fold.ax`, `ui/typeck/type_unknown.ax`.
   `WEAK-NATIVE 3`: none belong to this task's tests (the same count of 3 was reported at the T472 gate).
8. **Selfhost group covering `compiler/mir/builder.ax`.** `selfhost/mir`: `TOTAL 7 PASS 7 FAIL 0`.
9. **archcheck:** `260 files scanned, 0 violations`.
10. **Spec / process checks.** No new diagnostics, no `BOOTSTRAP-SHORTCUT`, no change under `bootstrap/axiom0`, no edit of a
    shared file that the task does not own or lock (`builder.ax` and `baseline-failures.txt` are in `locks:`).
    `baseline-failures.txt` lost exactly the two T541a lines (plus their orphaned header comment).

### Scope of the gate (derivation)

The full `taskgate.py` run (task tests + affected set derived from `compiler/mir` in `tools/affected_map.txt`: `tests/mir`,
`tests/verify`, `tests/run/drop`, `tests/run/unsafe`, `tests/ui/unsafe`, `tests/conformance/p13/e13_1_unsafe_ffi_addr`,
`tests/selfhost/mir`, `tests/selfhost/drop`, plus the selfhost fixedpoint) was started at 08:49 and cut after about 4 hours,
at the 240-minute cap, on the shared machine. Per the orchestrator decision (CLAUDE.md 2026-11-13 rule), I stopped it
(my own PID 11832 and its children only). The log was never written (taskgate buffers its output), so no partial result
is claimed. The wider affected set is deferred to the next periodic full run (14 of 25 accepted tasks since the last
sweep). The verdict rests on: the stage-2/stage-3 fixed point, the targeted 21/21, the mutations, the smoke set 58/58,
`selfhost/mir` 7/7 and archcheck 0 violations.

### Findings

None blocking.

### Follow-ups

- `taskctl.py snapshot` skips a file that is under `locks:` but not under `paths:` (the report notes `builder.ax` was
  copied by hand into the snapshot). The orchestrator widened the paths for this gate; this is worth a harness note.
- `taskgate.py` writes nothing to its log until it finishes, which made the 4-hour run unobservable; progress lines would help.

## Files changed
- tests/run/mangle/qa_t541a_drop_with_extern_named_methods.ax

VERDICT: PASS round=0
