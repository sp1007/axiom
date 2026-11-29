# T428n QA

## Round 0

Snapshot `build-snap-T428n` at HEAD `56502ca7` + the task change set (re-created with the bundle-fix commit 2885881e in it).

### Checks and evidence
1. **Change set** (`taskctl.py changes T428n`): `compiler/hir/lower.ax`, `compiler/mir/builder.ax`, the report and the 10 tests of
   the report. No REFUSED line for the engineer's files. After my 3 added tests it printed REFUSED for those 3 until they are
   listed in a `## Files changed` list (below). Both changed modules are in the task's `locks:`; `verifier.ax` and `typeck.ax`
   untouched, as the report says. `bundles regenerated: 47 generator(s), 164 file(s)`, no BUNDLES FAILED.
2. **Diff review.**
   - `builder.ax` (mir_build_expr): the enum-variant-constructor shortcut gets `&& ek != HIR_EXPR_STRUCT`. A struct-like
     variant literal carries a variant index in THIR but has field inits, not call args, so it used to become
     `aggregate(variant#k, [])`. It now reaches the existing `HIR_EXPR_STRUCT` branch (declaration-order operands,
     written-order evaluation). Correct and minimal.
   - `lower.ax` (lower_expr, EXPR_STRUCT): a field init with a null `expr` (shorthand) is lowered to an `HIR_EXPR_PATH` with the
     symbol the resolver bound to the field-init node. This is the exact `name: name` equivalent. No semantic choice
     beyond the spec (SPEC-02 shorthand).
   - No `BOOTSTRAP-SHORTCUT`, no new diagnostics (nothing to register), no shared file edited.
3. **Build.** `python tools/build_axiomc.py --out build --root . --stage 3 --opt both` in the snapshot (inputs unchanged, stages
   REUSED): `FIXED-POINT (O1) OK 991dfeaa4d2e2a24`, `FIXED-POINT (O0) OK 208e167df5b7c081`. This matches the report.
4. **Taskgate** (`python tools/taskgate.py --task T428n --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2`,
   log `_workspaces/T428n_qa_taskgate.log`, 2698 s): exit 0,
   `axtest TOTAL 472 PASS 470 FAIL 0 SKIP 2 XFAIL 0`; parts own 10 ids / 24 results all PASS, affected 228 ids (hir 6, mir 91,
   verify 29, run, selfhost 41 incl. every group of a touched module), smoke 35 ids over ~30 groups (always-cases
   `run/str/hello.ax`, `ui/typeck/type_unknown.ax`, `diff/002-arithmetic.ax` plus `archcheck`). `Failing ids: none`,
   `archcheck: clean (0 violations)`, `BASELINE OK`, no UNMATCHED/UNRESOLVED/MAP-NOTE/DEFERRED, cache `mismatch none`.
   `WEAK-NATIVE: 3 in the run; 0 in the task's own/changed tests`.
   Affected-set derivation: `compiler/hir/lower.ax` -> `tests/hir` (+ selfhost hir/resolve_hir/typeck/driver ... groups),
   `compiler/mir/builder.ax` -> `tests/mir`, `tests/verify`, `tests/run` and the selfhost mir/drop/verify/own_mir_verify groups
   (printed derivation in the log).
5. **Previous gate blocker.** `selfhost/own_mir_verify/bundles_current.test`: PASS in the taskgate and again alone after the
   snapshot refresh (`TOTAL 1 PASS 1`); the empty-bundle defect is fixed on HEAD. `selfhost/typeck_traits/bundles_current.test`
   also passes (inside the 470).
6. **Acceptance criteria.** Tests of the task: `axtest --filter run/enum_struct_variant --no-cache -j 2` after the refresh:
   `TOTAL 29 PASS 29 FAIL 0`, `WEAK-NATIVE 0` (7 run tests x interp/native/native-O1, 3 + 3 ui tests, plus my 1 run + 2 ui).
   Spec items checked one by one: declaration/reversed/shorthand order (construct_basic), written-order evaluation
   (eval_order), padding `{u8,i64,u16}`, nested in struct and array, by value in and out (mixed_layout), full/`..`/nested
   patterns (patterns), drop once (drop_field), the removed T428j self-assign case (self_assign), the three ui tests give
   `AX_TYPE_MISSING_FIELD`, `AX_TYPE_UNKNOWN_FIELD`/`AX_TYPE_DUPLICATE_FIELD`, `AX_NAME_UNRESOLVED`, not a verifier error.
   Stage-2 == stage-3 at O0/O1 (item 3).
7. **Native evidence (4a).** Each run test has an exact `// stdout:` and `modes: interp native` (the runner also runs
   native-O1), so every native leg compares bytes. Mutation spot-proof, in the snapshot only: changed the first line of
   `tests/run/enum_struct_variant/construct_basic.ax` from `// stdout: S 5 6\n...` to `S 5 7\n...` and ran
   `python tools/axtest.py --filter run/enum_struct_variant/construct_basic --compiler build/axiomc2.exe --no-cache -j 1`:
   `FAIL ... [interp]`, `[native]` and `[native-O1]` ("stdout differs at byte 4"), `TOTAL 3 PASS 0 FAIL 3`. Restored.
8. **Boundary cross-check (my tests).** Three tests the engineer did not write, all pass in all modes:
   - `qa_generic_shorthand_scopes.ax` (run, interp/native/native-O1): generic struct variant `G<T>.G { v, ok }`, zero-field
     `E.Z {}`, shorthand from a function parameter, from a `let mut` reassigned before the literal, from a loop-body local
     and from match-arm bindings, a struct variant nested inside another struct variant, a literal beside a module `const`.
   - `qa_shorthand_type_mismatch_ui.ax` (ui): a shorthand local of the wrong type gives `AX_TYPE_MISMATCH` at the field for a
     struct variant and for a plain struct (so the lowered path operand really reaches typeck). My first draft expected one
     error where two fields were wrong; the compiler was right, the test was fixed.
   - `qa_shorthand_use_after_move_ui.ax` (ui): `H.Held { g }` moves `g`; a later use gives `AX_MOVE_USE_AFTER_MOVE`
     (ownership sees the shorthand operand like `g: g`).
   No finding from these. I did not check by hand the "no `stdout:` directive prints the same bytes in both modes" rule:
   all run tests of the task carry a `// stdout:` and the same expectation passes in interp and native.
9. **Spec/scope.** No `bootstrap/axiom0` change (R7 not involved); no shared-file edit; modes are not narrowed
   (`interp native`, no `native-after`).

### Findings
None blocking.

Notes (not FAILs):
- The `..base` functional update of struct literals is unsupported (no HIR field); the report states this. Out of the task's
  scope, but the architect may want a follow-up task if SPEC-02 requires it.
- The shorthand now lowers to `HIR_EXPR_PATH`; the HIR dump of a shorthand changed (`(FieldInit "x" (ExprPath ..))`). No
  golden contains one (the affected `hir`/`typeck` groups pass).
- 2 SKIPs in the affected set are pre-existing (not caused by the change).

### Follow-ups
- None for the architect except the optional `..base` note above.

### Files changed
- tests/run/enum_struct_variant/qa_generic_shorthand_scopes.ax
- tests/run/enum_struct_variant/qa_shorthand_type_mismatch_ui.ax
- tests/run/enum_struct_variant/qa_shorthand_use_after_move_ui.ax

VERDICT: PASS round=0
