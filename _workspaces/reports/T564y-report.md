# T564y — CI fix: Windows bootstrap second error after T564z (fd0ab615)

## Cause
CI muse red at fd0ab615, Windows bootstrap step, failing later (~5 min)
than the T564z error. `axiom0 check` on the bundle reports 0 errors;
`axiom0 build` dies with an internal compiler error. Reproduced locally
by building frozen axiom0 on Linux with a POSIX host shim (host.c
replaced outside the repo; bootstrap/ untouched) and running
`axiom0 build` on the reduced stage-1 Windows bundle:

```
error: internal compiler error: TypeInterner: invalid id 0
note: at bootstrap/axiom0/src/types/interner.c:114
rc=134
```

Two T558o functions bind a raw pointer without a type annotation:
`drop_suffix_block` (compiler/mir/drop.ax) and `capture_block_span`
(compiler/own/unsafe.ax), both `let mut st = unsafe { (*blk).stmts };`.
The current compiler infers `*mut HirStmt`; frozen axiom0 leaves the
type id unset, and a later build pass (not reached by `check`) calls
`ax_type_get` with id 0. Same class as CI #318 / T564z.

## Fix
- compiler/mir/drop.ax: `let mut st: *mut HirStmt = unsafe { (*blk).stmts };`
  plus `use compiler.hir.hir.HirStmt`.
- compiler/own/unsafe.ax: `let mut st: *mut HirStmt = unsafe { (*blk).stmts };`
  (HirStmt already imported there).
Annotation only, no semantic change, no test/CI weakening.
Note: a third identical line in `refill_places_block`
(compiler/own/unsafe.ax, T558x WIP in the shared tree, not in HEAD) was
annotated the same way so it does not re-break bootstrap when it lands.

## Verification
- Reviewer: axiom0 build on the bundle rc 0 (321s), stage-1 runs.
- Local reproduction before fix: ICE above, rc=134. Local axiom0 build
  after fix (shim, reduced bundle): rc=0, 0 errors / 96 warnings,
  axiomc1.exe 32752128 bytes.
- axiom0_parse_check.py on clean tree + fix: AXIOM0-PARSE OK.
- Targeted `closure_refill iter_gen` (Linux, -j2, current snapshot
  compiler): TOTAL 57 PASS 29 FAIL 0 SKIP 28 (windows-only, not PASS),
  WEAK-NATIVE 0.
- Smoke: TOTAL 59 PASS 54 FAIL 0 SKIP 5 (windows-only, not PASS).

## Not verified
Windows leg itself (CI decides): axiom0 -> Stage-1/2/3 + fixed point,
hosted subset. Accept warning: compiler/mir/drop.ax and
compiler/own/unsafe.ax also carry uncommitted T558x WIP in the shared
tree; accept must not sweep it (stage only the annotation hunks or
accept after T558x lands).

## Files changed
- compiler/mir/drop.ax
- compiler/own/unsafe.ax
- _workspaces/reports/T564y-report.md

STATUS: COMPLETE round=0
