# T563d report — `yield` as the last line; readable generator errors

## What was wrong

1. `yield v` without `;` as the last line of a `for`/`while`/`loop`/`if`/`match`
   body was `AX_VERIFY_TYPE_MISMATCH`. MIR lowering of `yield`
   (`compiler/mir/lower/control.ax`) always stored its unit result into the
   destination place. In tail position that destination is the enclosing
   construct's place: a `never` loop temp, a break-value place, or the
   generator return place that `gen_lower` turns into `Option<Y>` — none of
   which is unit. With `;` the destination is a unit temp, so it worked.
   Fix: store the unit result only when the destination place really is
   unit-typed and is not the return place (`mir_drop_place_type`). The
   construct's other paths assign the destination, or it is never read.
2. `AX_GEN_SELF_BORROW_ACROSS_YIELD` and `AX_GEN_VIEW_ACROSS_YIELD` printed an
   empty text: `gen_emit_diag` (`compiler/own/unsafe.ax`) built the
   diagnostic with a zero-length message. The same held for the checker's
   `AX_MOVE_USE_AFTER_MOVE`. Fix: `GenVar` now records the binding name and
   the name of the local it borrows (from `view(x)`, a closure capture found
   through the type — struct/tuple/Option/Box/array/generic composites
   included — a copy of a holder, or an assignment), and every diagnostic
   carries a specific message naming the held value, the borrowed local and
   the remedy. A caller with no specific message gets the code's default
   message, so no generator diagnostic can be empty again.

Messages now read, for example:

- `` `c` borrows generator local `n` and is held across `yield`; make it again after the `yield`, or change `n` directly ``
- `` `h` borrows generator local `n` and is held across `yield`; make it again after the `yield`, or change `n` directly `` (struct holding a closure)
- `` `v` borrows generator local `x` and is held across `yield`; make it again after the `yield`, or change `x` directly `` (view)
- `` `tv` borrows `TLS_VAL` and is held across `yield`; make the view again after the `yield`, or copy the value before the `yield` ``
- `` the yielded value borrows `local_val`; yield an owned copy instead of a view into a generator local ``
- `` `b` is used after it was moved ``

## Tests

- `tests/run/generators/gen_yield_last_line.ax` (new): `yield` as the last
  line of `for`, `while`, `loop`, `if`/`else`, `match` arm (block arm and
  direct arm) and plain block, each block holding a droppable local;
  interp + native (-O0/-O1), exact stdout including the drop count (13).
- `tests/ui/generators/gen_diag_text.test` + `gen_diag_text_oracle.py`
  (new): exact message text for a closure, a `view`, a struct holding a
  closure, a TLS view, a yielded view and use-after-move; and a non-empty
  message for every code the generator checker emits plus the other
  `AX_GEN_*` codes (`AX_GEN_YIELD_OUTSIDE_GEN`, `AX_GEN_RETURN_VALUE`,
  `AX_GEN_RECURSIVE`, `AX_GEN_GPU_FORBIDDEN`), exercised through
  `check --json`.

No old test was changed; no golden/baseline/threshold changed; nothing was
added to `tests/windows-only.list`.

## Verification (snapshot `build-snap-T563d`, Linux, `-j 2`)

- `build_axiomc.py --stage 2`: FIXED-POINT (O1) OK
  `bdf002cebde316bda517a26b3596fbf2304e7960fc79b69a692c4540b9e25bf4`.
- Targeted `run/generators ui/generators --no-cache`: TOTAL 76, PASS 69,
  FAIL 3, SKIP 4 (windows-only), WEAK-NATIVE 0. The 3 FAILs are one test,
  `run/generators/gen_array_pattern_move.ax` in interp/native/native-O1
  (drop order `123` instead of expected `231`). This is pre-existing at
  HEAD, not caused by this task: the cached HEAD-base seed compiler
  (`axiomc2_O1_0001c7dc23d1e416`) prints the same `123` order on the
  unchanged test file.
- Smoke `--no-cache`: TOTAL 61, PASS 56, FAIL 0, SKIP 5 (windows-only),
  WEAK-NATIVE 0.
- `conformance/p15 --no-cache`: TOTAL 194, PASS 178, FAIL 0, SKIP 16,
  WEAK-NATIVE 0.
- `axiom0_parse_check.py --root build-snap-T563d`: OK.
- `archcheck.py`: 534 files, 0 violations.

## Not verified

- Windows leg and `axiom0 build` on the Windows bundle (CI decides); the
  4 targeted + 5 smoke + 16 p15 skips are windows-only, not PASS.
- Full taskgate/memgate (QA stage).
- `taskctl changes T563d` refuses because `compiler/mir/builder.ax`
  (another task's WIP, under this task's `compiler/mir` paths) is not in
  the list below, and because running task T599r shares
  `compiler/mir/lower/control.ax` and `compiler/own/unsafe.ax`; accept
  must stage only this task's hunks and not sweep in T599r's.

## Files changed
- compiler/mir/lower/control.ax
- compiler/own/unsafe.ax
- tests/run/generators/gen_yield_last_line.ax
- tests/ui/generators/gen_diag_text.test
- tests/ui/generators/gen_diag_text_oracle.py
- _workspaces/reports/T563d-report.md

STATUS: COMPLETE round=0
