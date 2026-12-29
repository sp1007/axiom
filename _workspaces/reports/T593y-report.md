# T593y report

## Round 0

Root cause: not the destructor and not Box. T590's mut_view hole tracking
marked generated async save/restore places as holes. In a lowered `async fn`
poll body `_1` is the generated state pointer; the restore moves
(`p = move (*_1).1` for a droppable parameter, `b = move (*_1).field` for a
local live across an await) are moves out of a `mut_view` place, so
`drop_collect_view_place` recorded them with `hole = true`. Executing a
restore clears that view flag, so when the resumed poll then panicked, the
T590 hole check at the head of the cleanup chain saw a clear flag and routed
to the double-panic abort ("panic in a destructor during unwinding", exit
101) before any cleanup drop ran. That is why every
`panic_after_await` test with a restored droppable failed identically, while
a panic before any restore executed (local created in the body, panic before
the await) still dropped correctly.

Fix (`compiler/mir/drop.ax` only): new `drop_is_async_state_place` recognises
`(*_1).*` places in an `async_lowered` body (original locals are renumbered
past `_4`, so `_1` deref places are generated state traffic only).
`drop_collect_view_place` no longer marks such places as holes, and
`drop_mark_operand_extraction` skips extractions whose holder was copied from
a state field. User `mut_view` holes inside async bodies are unaffected:
their places root at renumbered original locals, not `_1`. Pointer binding
annotated (`*mut MirProjection`); no `field < expr`.

Verification (snapshot `build-snap-T593y`, Linux, python3, -j2):

- `build_axiomc.py --stage 3`: FIXED-POINT (O1) OK,
  sha256 `d6e3a62c3761a4f8...`, peak 866.4 MB (long wall was the bootstrap
  RAM gate waiting on parallel work, stage itself 58.49s).
- Minimal repro (droppable async parameter, panic before await):
  `start / drop param / done`, rc 0 (was exit 101, no drop).
- `box_across_await.ax` interp: exact expected stdout
  `boxed 7 / resumed / drop tok 9 / drop tok 7 / worker=panicked
  msg=division by zero`, rc 0 — each Box dropped exactly once, reverse order.
- Targeted `panic_after_await mut_view_hole` `--no-cache`:
  TOTAL 54 PASS 26 FAIL 0 SKIP 28 (native legs windows-only on Linux),
  WEAK-NATIVE 0. The T590 hole tests still pass, so genuine holes still abort.
- Affected `std/async` `--no-cache`: TOTAL 262 PASS 96 FAIL 0 SKIP 166.
- Smoke: TOTAL 59 PASS 54 FAIL 0 SKIP 5. Archcheck 511 files, 0 violations.
  Harness OK.

Native `--panic unwind` legs are windows-only; final proof is Windows CI
after push. No commit/push, `docs/` untouched.

## Files changed
- compiler/mir/drop.ax
- _workspaces/reports/T593y-report.md

STATUS: COMPLETE round=0
