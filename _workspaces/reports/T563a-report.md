# T563a report — E14.3 generator drop flags and panic state

## Summary
Generators now keep drop flags in the state through the same mechanism as `async fn`
(T428h), instead of saving every live local with `flag = true` and a leaf count of 0:
`async_lower.ax` exports the shared `async_flag_layout` (which locals keep flags, whole-local
`bool` plus init/`u8` per-leaf flags for partial moves) and `async_emit_flag_marker`
(the dispatch-block marker `mir_drop_elaborate` reads), and `gen_lower.ax` uses both.
A live-across-yield parameter gets its own live field separate from the captured-parameter
field, exactly like a lowered `poll` body, so the first `next()` loads it out of the capture
field (arming its flag) and save/restore moves leave the flag alone. A local also keeps its
flag when the yielded value moves out of it (the builder yields a temp, so `yield p` moves
the temp and `_0 = Option.Some(move temp)` clears its state-kept flag). Per-state drop
metadata now carries the real flag field and leaf count, so `drop_expand_coroutine` drops
exactly the values still owned: conditional moves, yielded owned values, enum payloads bound
by `match`, struct-field / array-pattern partial moves.

Panic state (SPEC-62 AXS-GEN-004 (2)): `bb_start` and every `bb_resume_k` set
`state_tag = STATE_COMPLETE` before running body code (a yield overwrites it with its state),
so a panic during `next()` leaves the generator completed — later `next()` returns
`Option.None` and the drop glue drops nothing from the state — while the frame cleanup chain
drops the live locals. That chain was previously unreachable from a generator body:
`gen_lower.ax` remapped an unwind edge of 0 ("none") to the first original block, hiding it
from `mir_drop_elaborate` step 4b; unwind edges of 0 now stay 0, as in `async_lower.ax`.
That leak (a local created after a yield) is what `gen_unwind` caught.

## Files changed
- compiler/mir/async_lower.ax
- compiler/mir/gen_lower.ax
- tests/run/generators/gen_array_pattern_move.ax
- tests/run/generators/gen_box_payload.ax
- tests/run/generators/gen_cond_move.ax
- tests/run/generators/gen_loop_moved_live_next.ax
- tests/run/generators/gen_match_payload.ax
- tests/run/generators/gen_next_after_panic.ax
- tests/run/generators/gen_partial_move.ax
- tests/run/generators/gen_unwind.ax
- tests/run/generators/gen_yield_owned.ax
- tests/windows-only.list

## Tests
- The five review programs moved to `tests/run/generators/` with expected stdout unchanged.
- New: `gen_box_payload` (Box parameter/local yielded out, Box moved on one path),
  `gen_loop_moved_live_next` (moved in iteration 0, live across later yields),
  `gen_array_pattern_move` (rest-pattern element and exact-pattern element moved before a
  yield), `gen_next_after_panic` (`next()` after a caught panic returns `Option.None` twice,
  no second drop).
- `tests/windows-only.list`: new native/native-O1 entries for `gen_unwind` and
  `gen_next_after_panic` (`--panic unwind` is not supported on x86_64-linux yet; their native
  legs read from Windows CI). No existing test, golden, baseline or threshold was changed.

## Verification
- Snapshot `build-snap-T563a` (HEAD d68272e + this change set): `python3 tools/build_axiomc.py
  --stage 3` — `FIXED-POINT (O1) OK`, sha256(axiomc2) == sha256(axiomc3) ==
  80e0170532c0682877216cfe41e1c3d0a086011859c64f9c5762026a618e1dd6 (8188504 bytes); the build
  waited out the bootstrap memory gate (336 MB free) before stage A, then each stage peaked
  at about 877 MB.
- `python3 tools/axtest.py -j2 run/generators mir/generators` in the snapshot:
  TOTAL 49 PASS 45 FAIL 0 SKIP 4 XFAIL 0, `WEAK-NATIVE 0`, WINDOWS-ONLY skipped 4
  (the native/native-O1 legs of `gen_unwind` and `gen_next_after_panic`). All five review
  programs pass interp/native/native-O1 (`gen_unwind` interp on Linux) with their expected
  stdout unchanged; the four new tests pass the same legs (`gen_next_after_panic` interp).
- `python3 tools/axtest.py -j2 run/async` in the snapshot: TOTAL 241 PASS 205 FAIL 0
  SKIP 36 XFAIL 0, `WEAK-NATIVE 0` (36 windows-only skips, pre-existing patterns).
- `python3 tools/axtest.py --smoke -j2` in the snapshot: TOTAL 60 PASS 55 FAIL 0 SKIP 5;
  `WEAK-NATIVE 1` is the pre-existing smoke pick `opt/qa_dce_run.ax [native]`, not a test
  from this change.
- `python3 tools/archcheck.py`: 512 files scanned, 0 violations.
- `python3 tools/axiom0_parse_check.py --root build-snap-T563a`: `AXIOM0-PARSE OK`.
- `taskctl.py changes T563a`: exit 0, lists exactly the files above plus this report.
- Extra probes (not committed): yield of a struct field, conditional partial move,
  reassignment after a conditional move, a suspended inner generator dropped with its outer
  generator, conditional enum-payload move, and a `Box` struct field moved on one path —
  every value dropped exactly once in each drop state checked.

## Not verified
- Windows native/native-O1 legs of `gen_unwind` and `gen_next_after_panic` (windows-only
  entries above; result read from Windows CI). Their interp legs pass on Linux; no skip is
  counted as a pass above.
- The full taskgate was not run at the impl step (per AGENTS.md it runs at QA); targeted
  generator/async tests, smoke, archcheck and the axiom0 parse check were run instead.
- `harness_check.py` reports the pre-existing environment problem `core.hooksPath is
  '/dev/null'` (plus the optional guard-hook warning); not changed here, no commit was made.

STATUS: COMPLETE round=0
