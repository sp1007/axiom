# T590 report — mut_view move requires re-initialisation (impl round 1)

## Summary

Implemented SPEC-11 AXS-CAP-012 rules 2–3 / ADR-0067 D2, but the task is **blocked on a path
extension**: one pre-existing test outside the task paths breaks the new rule, and the
`--panic unwind` run tests need `tests/windows-only.list` entries for their native legs on
Linux. Everything inside the task paths is done and verified; no check was weakened.

## What was implemented

### Static hole check (`compiler/own/init.ax`)

A forward may-analysis over the MIR CFG, run at the end of `own_check_init_in_scope` when the
init/move check found no error (so owner-like sees `T: Copy` bounds), on every body including
closure bodies:

- A **hole** opens when an owner-like value is moved/copied out of a place reached through
  `mut_view` derefs only (a `view`/raw-pointer deref is rule 1 / SPEC-50, not this rule), by an
  explicit drop of such a place, or by a nested-pattern extraction from a scrutinee temporary
  copied from behind a `mut_view` (`let Option.Some(z) = q`). The scrutinee-holder copy itself
  only inspects and opens nothing; a covering assign before the extraction seals the hole, so
  extracting an already-detached owned value is not a new hole.
- While a hole may be open, any read, view, second move, discriminant/len, drop, or passing /
  returning the covering capability (`take(p)`, `view(*p)`) of a place that may overlap it
  (prefix, sub-place, or index-ambiguous) is `AX_MOVE_USE_AFTER_MOVE` with a moved-here label
  and help naming the exact reassign form. Disjoint fields stay usable.
- A store closes a hole only if it exact-covers it **through** the `mut_view`; rebinding the
  capability (`p = ...`, `h.v = ...`) or storing into a sub-place of the hole is a use error.
  The drop-before-store terminator is skipped (the view drop flag decides).
- Returning with a hole open, or suspending (`await`) with a hole open, is
  `AX_MOVE_OUT_OF_PLACE` at the move / suspend point with the assign-on-every-path help.
- `unsafe fn` bodies are exempt (std `mem.swap` re-initialises through raw pointers; its author
  carries the rule, as for raw-pointer places).

Before the fix, the g1/g2/g3 shape checked clean and ran `drop / end / drop` (double drop);
now `check` rejects it at the move with the function-ends-here label.

### Unwind abort (`compiler/mir/drop.ax`)

View drop-flag entries gained a `hole` bit, set for real move operands / explicit drops and
for nested-pattern extractions, but not for scrutinee-holder copies or func/discr/cond
operands. Under `--panic unwind`, cleanup first checks each hole flag: flag clear means
unwinding with an open hole, which branches to the existing double-panic abort block
(exit 101) before any cleanup drop runs, so the moved value is dropped at most once and
`catch_unwind` in the caller never sees it. No normal-path cost. The abort stderr text is the
existing "panic in a destructor during unwinding" wording; the tests pin stdout + exit code.

## Verification (impl scope: targeted + smoke + archcheck in snapshot)

- `python3 tools/build_axiomc.py --stage 3`: **FIXED-POINT (O1) OK**,
  sha256 `ccceb9153d3ecba50faf21f4fc5508c439287604b933c1dce3e38b1c9ef7c05c` (8062168 bytes).
  The compiler and std bodies pass the new check (one call site in `own_check_init_in_scope`
  needed reborrows instead of moving `body`/`sink`).
- `axtest -j 2 mut_view_hole`: **14 PASS / 0 FAIL / WEAK-NATIVE 0** — ui: never_reassigned
  (g1), conditional_reassign + early_return (g2 both variants), read_while_open (g3),
  loop_move, nested_field, match_arm_no_assign, call_holed_mut_view, await_in_hole; run
  (interp/native/native-O1): reassign_forms (`p.r = f(p.r)`, swap two fields, assign both
  branches, parent assign after sub-place move, disjoint field, match-arm assign — each value
  dropped once); run (interp, `--panic unwind`): unwind_abort + unwind_abort_nested, exit 101,
  stdout `boom\ndrop\n`, no `caught`/`end`.
- Targeted affected groups `-j 2`: mut_view_hole, move_out_view, match_view, read_only_writes,
  ui/cap, ui/closure, run/closure, run/trait_default_own, ui/trait_default_own,
  catch_unwind_box, enum_drop, own_mut_view_fields — **851 PASS / 3 FAIL / 35 SKIP**, the only
  failures being the blocked test below (all three modes). ui/own, run/own, ui/move, run/move,
  ui/async, run/async, run/std, ui/std — **369 PASS / 3 FAIL / 36 SKIP**, same single test.
  Nested-pattern false positives found by match_view (let-else chains, guard matches,
  assign-before-extraction) were fixed in the analysis, not by weakening it.
- Snapshot `build-snap-T590`: mut_view_hole 13/13 at snapshot time, `--smoke` 56 PASS /
  0 FAIL / 5 SKIP, `tools/archcheck.py` 511 files, 0 violations. `harness_check.py`: HARNESS OK.
- Full taskgate / memgate are QA's gate and were not run at impl.

## Blocked: paths extension needed

1. **`tests/run/own_mut_view_fields/qa_adv_drop_paths.ax` breaks the rule** (acceptance:
   list it with reason before changing — that directory is not in T590 `paths:`).
   `Holder.cycle` moves `self.g2` out on even loop iterations and re-assigns it on odd ones:
   the hole is open across iterations, a second move may run with it open, and the CFG has an
   exit path with the hole open. That is exactly what AXS-CAP-012 rule 2 forbids, so the new
   check rejects it in all modes:
   `error[AX_MOVE_OUT_OF_PLACE]: cannot move 'self.g2' out of a 'mut_view' without assigning
   it again` at line 50. Proposed rewrite once paths are extended: move and re-assign in the
   same iteration (keeping the dynamic-flag-across-iterations intent via the conditional
   assign value), updating the expected stdout. No other own_mut_view_fields case breaks.
2. **`tests/windows-only.list`** entries for `run/mut_view_hole/unwind_abort.ax` and
   `run/mut_view_hole/unwind_abort_nested.ax` native/native-O1 legs
   (`--panic unwind` is unsupported on x86_64-linux), matching the catch_unwind_box entries,
   so the tests can drop `modes: interp` and run native on Windows. That file is also outside
   `paths:`.

## Files changed

- compiler/own/init.ax
- compiler/mir/drop.ax
- tests/ui/mut_view_hole/never_reassigned.ax
- tests/ui/mut_view_hole/conditional_reassign.ax
- tests/ui/mut_view_hole/early_return.ax
- tests/ui/mut_view_hole/read_while_open.ax
- tests/ui/mut_view_hole/loop_move.ax
- tests/ui/mut_view_hole/nested_field.ax
- tests/ui/mut_view_hole/match_arm_no_assign.ax
- tests/ui/mut_view_hole/call_holed_mut_view.ax
- tests/ui/mut_view_hole/await_in_hole.ax
- tests/run/mut_view_hole/reassign_forms.ax
- tests/run/mut_view_hole/unwind_abort.ax
- tests/run/mut_view_hole/unwind_abort_nested.ax
- tests/run/own_mut_view_fields/qa_adv_drop_paths.ax
- tests/windows-only.list
- tests/run/unsafe/oracle_ub_alias/qa_ok_generic_fn.ax

## Round 1 (architect unblock)

Paths extended with `tests/run/own_mut_view_fields` and `tests/windows-only.list`.
`Holder.cycle` now moves and re-assigns in the same iteration and overwrites in the
next, keeping the dynamic-flag intent (assign after move drops nothing, overwrite
drops once); expected stdout updated. The two unwind tests now declare
`modes: interp native` with windows-only entries for their native/native-O1 legs
(`--panic unwind` unsupported on x86_64-linux), so they run native on Windows CI.

Verification in refreshed snapshot: stage-3 FIXED-POINT (O1) OK (same sha256
`ccceb915…`), targeted `mut_view_hole own_mut_view_fields` --no-cache TOTAL 36
PASS 32 FAIL 0 SKIP 4 (windows-only native legs), WEAK-NATIVE 0; smoke 56 PASS /
0 FAIL / 5 SKIP; archcheck 511 files 0 violations; HARNESS OK.

## Round 2 (QA FAIL fix)

QA round 1 taskgate failed only on old T542 test
`tests/run/unsafe/oracle_ub_alias/qa_ok_generic_fn.ax`: `peek<T>(v: view<T>) -> T
{ *v }` moves `T` out of a view, blocked by T589's check (missed by its affected
set, surfaced via T590's). Architect extended paths; `peek` now takes `T: Copy`
(only instance is u32), keeping the UB-alias intent — generic raw-pointer write
plus view read before it. No baseline, check unchanged.

Verification in refreshed snapshot: targeted `qa_ok_generic_fn mut_view_hole`
--no-cache TOTAL 21 PASS 17 FAIL 0 SKIP 4 (windows-only native unwind legs),
WEAK-NATIVE 0; smoke TOTAL 60 PASS 55 FAIL 0 SKIP 5; archcheck 511 files
0 violations.

STATUS: COMPLETE round=2
