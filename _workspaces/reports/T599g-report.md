# T599g report — E14.6 obvious spellings around `let`, `if` and `panic`

Recovery round 0: WIP was already in the tree; completed and verified in
snapshot `build-snap-T599g` (Linux, `-j 2`).

## What changed
- Deferred `let` (SPEC-03 AXS-SEM-045): typeck tracks must/may-initialised
  flow state (`compiler/types/typeck.ax`, `compiler/types/check/exprs.ax`);
  branches merge must-AND / may-OR, diverging arms count for neither side,
  loop bodies may-initialise, closure captures do not initialise the outer
  binding. A second assignment on a path, an assignment in a deeper loop
  than the declaration, or an assignment inside a capturing closure is
  refused with a message naming `let mut x`.
- `never` ends the path: MIR builder prunes the impossible successor of a
  constant-false assert (`panic`) and of a `-> never` call, replacing
  `never` operands in the unreachable continuation with constants of the
  expected type (`compiler/mir/builder.ax`). The block pointer is re-fetched
  after `mb_new_bb`/`mb_new_temp`, which may reallocate the block array —
  without that, the first pruned assert in a body kept its join edge and a
  nested `x = if c { 3 } else { panic(..) }` read `x` as uninitialised.
- Partial move: a destructuring `let` moves only the parts it binds by
  value that are not `Copy` (`compiler/own/init.ax`); extraction from a
  pattern holder copied from a named local is rewritten to read the source
  place directly and the holder copy is neutralised, so drop elaboration
  sees a partial move and the rest drops at the source's scope end, not
  right after extraction. Downcast (match scrutinee) holders are not
  rewritten; a holder copied from a temporary keeps its drop, so
  `let W { k, .. } = make()` still drops the rest of the temporary once.
  Holders referenced by inline asm / atomic statements are not rewritten.
- Expected type reaches both arms of `if`, all arms of `match` and the end
  of a block (literals, `Option.None`, empty arrays, closures);
  `print_int` passes `i64` as expected only for literal/`if`/`match`/block
  arguments, so `print_int(self.id)` with an `i32` field stays accepted.

## Tests
- `tests/run/obvious_flow`: `let_arms`, `never`, `patuse`, `expected`,
  `nested` (nested in themselves, match guard, `view`, `mut_view`), exact
  stdout with droppable values and drop counts, interp/native/native-O1.
- `tests/ui/obvious_flow`: second assignment, may-assignment, loop and
  for-loop assignment, closure assignment, missing arm (if and match),
  moved part; messages say what to write (`let mut x`).

## Verification (snapshot, Linux, `-j 2`)
- `build_axiomc.py --stage 3`: `FIXED-POINT (O1) OK`
  sha256 `d9f87b5690c71f4bce1e40a6154bc1c3e7d8f42ea3db0ac0e200bba9c568ffde`.
- Targeted `obvious_flow` `--no-cache`: TOTAL 23 PASS 23 FAIL 0 SKIP 0,
  WEAK-NATIVE 0.
- Smoke: TOTAL 61 PASS 56 FAIL 0 SKIP 5 (windows-only), WEAK-NATIVE 0.
- `archcheck`: 534 files scanned, 0 violations.
- `axiom0_parse_check --root build-snap-T599g`: AXIOM0-PARSE OK.

## Round 1 (QA FAIL round 0 fix)
- Golden change (AGENTS.md rule 6): `tests/mir/intrinsics/assert_panic.mir`
  re-blessed in snapshot (560 -> 598 bytes). Reason: the never-pruning in
  `compiler/mir/builder.ax` now sends the constant-false panic assert's
  return edge to a new `unreachable` block (bb5) instead of the return
  block (bb3), because that edge can never be taken; this is the intended
  shape change, not a regression. Architect extended paths with
  `tests/mir` for this.
- Verification (snapshot `build-snap-T599g`, Linux, `-j 2`): targeted
  `mir/intrinsics obvious_flow --no-cache` TOTAL 27 PASS 27 FAIL 0 SKIP 0,
  WEAK-NATIVE 0; smoke TOTAL 60 PASS 55 FAIL 0 SKIP 5 (windows-only),
  WEAK-NATIVE 1; `axiom0_parse_check --root build-snap-T599g`:
  AXIOM0-PARSE OK. Full taskgate/memgate left to QA round 1.
- `taskctl changes T599g` still refuses only `compiler/own/unsafe.ax`
  (another task's WIP, not listed, must not be swept; accept with
  `--allow-unlisted`).

## Not verified
- Windows leg (CI decides), including `axiom0 build` on the Windows bundle.
- Full taskgate / memgate (QA round).
- Note for accept: snapshot had to drop another task's uncommitted
  `compiler/own/unsafe.ax` WIP (inside this task's `compiler/own` path) to
  build; that file is not part of this change set and must not be swept
  into the T599g commit.

## Files changed
- compiler/mir/builder.ax
- compiler/own/init.ax
- compiler/types/check/calls.ax
- compiler/types/check/exprs.ax
- compiler/types/typeck.ax
- tests/run/obvious_flow/expected.ax
- tests/run/obvious_flow/let_arms.ax
- tests/run/obvious_flow/nested.ax
- tests/run/obvious_flow/never.ax
- tests/run/obvious_flow/patuse.ax
- tests/ui/obvious_flow/closure_assign.ax
- tests/ui/obvious_flow/for_loop_assign.ax
- tests/ui/obvious_flow/loop_assign.ax
- tests/ui/obvious_flow/match_missing_arm.ax
- tests/ui/obvious_flow/may_assign.ax
- tests/ui/obvious_flow/missing_arm.ax
- tests/ui/obvious_flow/moved_part.ax
- tests/ui/obvious_flow/second_assign.ax
- tests/mir/intrinsics/assert_panic.mir
- _workspaces/reports/T599g-report.md

STATUS: COMPLETE round=1
