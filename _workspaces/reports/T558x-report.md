# T558x report — one hidden flag per guarded place

## Cause

T558o made one hidden flag capture per captured variable, but the flag guards a
member place. A closure refilling two members (`h.v`, `h.other`) shared one
flag between both places, so a panic in the second refill left the flag armed
by the first: the empty member dropped again and the refilled one never did
(with `Vec` members, a double free). `drop_adopt_push` also deduped adoptions
by local, flag and projection *count*, so `h.v` and `h.other` collapsed into
one adoption. Reproduced with the review programs in
`_workspaces/reports/T558x/` before the fix (`d1 d20 | d2 d21 d21`,
`d1 d30 | d2 d50`, heap `AX_UNSAFE_INTERP_UB`).

## Fix

- `compiler/own/unsafe.ax`: the refill analysis scans the closure definition
  for the distinct places of the captured variable it refills (assignment
  destinations rooted at the owner symbol, field/tuple projection chains) and
  appends **one hidden flag capture per place**. A single guarded place keeps
  the T558o symbol (owner | top bit); several places each get a symbol
  carrying a 15-bit hash of the projection chain above the owner's low 16
  bits, so two closures refilling the same place share one flag local in the
  owner and different places never do. Flag captures propagate through
  enclosing closures per place, and rollback removes them per place.
  Unguardable forms are refused (capture stays `CAP_MOVE`, so the ordinary
  move-out refusal reports them, as before T558o): overlapping places (one a
  prefix of another, e.g. whole variable plus a member), more than 16
  places, a chain deeper than 32 projections, a hash collision between
  distinct places of one closure, or several places of a variable whose
  symbol does not fit the low 16 bits.
- `compiler/mir/drop.ax`: `drop_adopt_push` compares every projection, not
  just the count. Adoption collection groups flag captures by owner variable
  and matches each scanned member place to its own flag by the symbol's place
  hash, both at closure construction in the owner and inside the closure body
  (entry check per guarded place). The member-place scan now follows chains
  up to 32 projections (was 8, which fell back to guarding the whole
  variable and leaking siblings).

No flag is created where no panic can happen between move and refill, and
none under `--panic abort` (unchanged from T558o).

## Tests

New in `tests/run/closure_refill/` (expected drops written from a hand model
independent of the compiler: each successful `step` drops its argument, a
panicking `step` drops its argument on unwind, then live fields drop in
declaration order):

- Review programs: `unwind_two_members_second` (`d1 d20 | d2 d21 d3`),
  `unwind_two_members_first`, `unwind_nested_members`
  (`d1 d30 | d2 d50 d31`), `unwind_heap_members` (two `Vec` members,
  `| d5 d5 d5`, exit 101), `unwind_two_vars_members`.
- Matrix: 3 members with a panic in each refill of the first call
  (`unwind_three_members_first1..3`) and of the second call
  (`unwind_three_members_panic1..3`); tuple elements
  (`unwind_tuple_members`); different depths (`unwind_nested_members`);
  10 projections deep, past the old limit of 8 (`unwind_deep_member`).
- The T558o converted refusals stay accepted (whole `closure_refill` suite
  green) and `unwind_no_refill_err` stays refused
  (`AX_MOVE_USE_AFTER_MOVE`, checked directly).
- Ad hoc, not committed: a nested closure refilling two members drops
  `d1 d20 | d2 d21 d3` exit 101; the overlapping whole-plus-member form is
  refused on the second call.

## Verification (snapshot `build-snap-T558x`, Linux, `-j 2`)

- `FIXED-POINT (O1) OK`: sha256
  `f7d641533529a60deed0458716c378a799d006d80bbdc6531e0a18e4a7331e42`.
- Review programs via interpreter: `two_second` `d1 d20 | d2 d21 d3`,
  `nested2` `d1 d30 | d2 d50 d31`, `heap` `| d5 d5 d5`, all exit 101;
  `two_second_first` and `two_vars` unchanged.
- Targeted: `axtest -j 2 closure_refill closure_capture` — TOTAL 479
  PASS 413 FAIL 0 SKIP 66 (skips are windows-only native unwind legs; skipped
  on Linux is not PASS, native `-O0`/`-O1` unwind runs on Windows CI).
- `axtest -j 2 conformance/p15` — TOTAL 194 PASS 178 FAIL 0 SKIP 16.
- `axtest -j 2 --smoke` — TOTAL 58 PASS 53 FAIL 0 SKIP 5.
- `tools/archcheck.py` — 528 files scanned, 0 violations.
- `tools/axiom0_parse_check.py --root build-snap-T558x` — `AXIOM0-PARSE OK`.
- Not run: full taskgate / memgate (QA), Windows native unwind legs.
- `taskctl changes T558x` is REFUSED only because running task T564y also has
  `compiler/mir/drop.ax` and `compiler/own/unsafe.ax` in its paths; the file
  list below is exact.

## Files changed

- compiler/mir/drop.ax
- compiler/own/unsafe.ax
- tests/run/closure_refill/unwind_deep_member.ax
- tests/run/closure_refill/unwind_heap_members.ax
- tests/run/closure_refill/unwind_nested_members.ax
- tests/run/closure_refill/unwind_three_members_first1.ax
- tests/run/closure_refill/unwind_three_members_first2.ax
- tests/run/closure_refill/unwind_three_members_first3.ax
- tests/run/closure_refill/unwind_three_members_panic1.ax
- tests/run/closure_refill/unwind_three_members_panic2.ax
- tests/run/closure_refill/unwind_three_members_panic3.ax
- tests/run/closure_refill/unwind_tuple_members.ax
- tests/run/closure_refill/unwind_two_members_first.ax
- tests/run/closure_refill/unwind_two_members_second.ax
- tests/run/closure_refill/unwind_two_vars_members.ax
- _workspaces/reports/T558x-report.md

STATUS: COMPLETE round=0
