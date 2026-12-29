# T593 report — `[e; N]` requires `Copy`; no move out of an array element (impl rounds 0-1)

## Summary

Implemented SPEC-10 AXS-OWN-008 for owner-like types (the T589 predicate) inside the task
paths, but the task is **blocked on a path extension**: one pre-existing test outside the
task paths, `tests/run/array_move/qa_generic_copy_and_partial_move.ax`, moves a bare type
parameter out of an array element (`fn take_first<T>(a: [2]T) -> T { a[0] }`), which the new
check correctly rejects. Its stated intent is that the generic indexed move stays accepted
for `Copy` types, so the fix is adding the `T: Copy` bound it already assumes. No check was
weakened and the file was not edited.

## What was implemented

### Repeat check (`compiler/own/init.ax`)

- `own_repeat_owner_like_ty` / `own_report_repeat`: a repeat rvalue whose element type is
  owner-like (destructor, `mut_view`, closure, coroutine, owned `dyn`, or a type parameter
  without a `Copy` bound, transitively) is `AX_TRAIT_UNSATISFIED_BOUND` at the element
  expression, naming the element type; the help names the exact replacement
  (`write each element separately, or use a `Copy` element type`, and for a parameter
  `add a \`T: Copy\` bound, or write each element separately`). Both the exact visitor and
  the 1-bit solver report it, so `check` rejects the generic body itself.
- `own_is_indexed_drop_move` now uses the owner-like predicate instead of `needs_drop`, so
  moving a `mut_view` (or closure/coroutine/`dyn`/unbounded parameter) element, a field of
  an element, or a pattern payload on an element out by index is `AX_MOVE_OUT_OF_PLACE`,
  as the droppable forms already were since T558l. Plain non-`Copy` structs without a
  destructor stay for T594.

### Known counts 0 and 1 (`compiler/mir/builder.ax`)

- `mb_repeat_known_len` reads the array type length, treating a const-parameter count
  (length 0 until substitution, symbol not in `symbol_consts`) as unknown.
- A known `[e; 1]` lowers to a one-element aggregate, moving `e`; a known `[e; 0]`
  evaluates `e`, drops it once at once (explicit drop terminator, as `drop(e)` builds),
  and yields an empty aggregate. A repeat rvalue therefore always duplicates its element,
  which is what the own check above keys on. This also removes the
  `AX_VERIFY_MISSING_DROP` internal error both forms produced at HEAD.
- Using the moved place afterwards is `AX_MOVE_USE_AFTER_MOVE` for both counts.

### Tests

- `tests/ui/array_repeat_own`: repeat of a droppable, of a `mut_view`, of an unbounded
  parameter, and with a const-parameter count; indexed moves of a `mut_view` element, a
  droppable element, an element field, and a pattern payload on an element; two `.test`
  files pinning the message and both help forms.
- `tests/run/array_repeat_own/valid.ax` (interp, native, native-O1, exact stdout):
  `[r; 1]`, `[R; 0]` dropping before the next print, `T: Copy` repeat in a generic body,
  `view(s[i])`, `s[i].n` with a `Copy` field, whole-array move, `Copy` repeat, and
  `[mut_view(x); 1]` / `[mut_view(y); 0]`. Every `R` drops exactly once.

## Verification (impl scope: targeted + smoke + archcheck in snapshot `build-snap-T593`)

- `python3 tools/build_axiomc.py --stage 3`: **FIXED-POINT (O1) OK**,
  sha256 `ce94280de3c26c5328dbcbcd120a5672a78d425c0a8277176b37ae16a71cb5fc`
  (8066448 bytes, peak ~866 MB; the build waited ~10 min for RAM first). The compiler and
  std bodies pass the new check unchanged, so no std body needed fixing.
- Task-table repros: `[mut_view(x); 2]`, `[R { x: 1 }; 2]`, generic `[t; 2]` and
  const-parameter `[r; N]` are `AX_TRAIT_UNSATISFIED_BOUND` at `e` under `check`;
  `[r; 1]` runs `7 / drop 7`; `[R { x: 9 }; 0]` runs `drop 9 / done`; indexed moves of
  droppable and `mut_view` elements, element fields and pattern payloads are
  `AX_MOVE_OUT_OF_PLACE`.
- `axtest -j 2 array_repeat_own`: **13 PASS / 0 FAIL / WEAK-NATIVE 0**.
- `axtest -j 2 move_out_view enum_drop read_only_writes mut_view_hole array_repeat`:
  **74 PASS / 0 FAIL / 4 SKIP / WEAK-NATIVE 0**.
- `axtest -j 2 own_ array index_`: 478 PASS / **3 FAIL** / 28 SKIP — the 3 fails are the
  three legs of the one blocked test named above
  (`run/array_move/qa_generic_copy_and_partial_move.ax`, `a[0]` at line 20).
- `axtest -j 2 --smoke`: **54 PASS / 0 FAIL / 5 SKIP**. `tools/archcheck.py`: 511 files,
  0 violations. `harness_check.py`: HARNESS OK.

## Round 1

Architect extended `paths:` with `tests/run/array_move`. Added the `T: Copy` bound to
`take_first` in `tests/run/array_move/qa_generic_copy_and_partial_move.ax`, keeping its
intent (generic indexed move accepted for `Copy` types; the 2D replacement half is
untouched); no check weakened. Iteration by value over a droppable array was already
rejected before this task (T558l) and array patterns do not parse yet (T558s); neither is
changed here.

Verification in refreshed snapshot `build-snap-T593`:
- `axtest -j 2 qa_generic_copy_and_partial_move array_repeat_own array_move`:
  **53 PASS / 0 FAIL / 2 SKIP / WEAK-NATIVE 0** (the previously failing test now passes
  all legs).
- `axtest -j 2 --smoke`: **54 PASS / 0 FAIL / 5 SKIP**.
- `tools/archcheck.py`: 511 files, 0 violations.

## Files changed

- compiler/mir/builder.ax
- compiler/own/init.ax
- tests/run/array_move/qa_generic_copy_and_partial_move.ax
- tests/run/array_repeat_own/valid.ax
- tests/ui/array_repeat_own/elem_field_move.ax
- tests/ui/array_repeat_own/elem_move_drop.ax
- tests/ui/array_repeat_own/elem_move_mut_view.ax
- tests/ui/array_repeat_own/elem_pattern_move.ax
- tests/ui/array_repeat_own/generic_help.test
- tests/ui/array_repeat_own/help.test
- tests/ui/array_repeat_own/repeat_const_param.ax
- tests/ui/array_repeat_own/repeat_drop.ax
- tests/ui/array_repeat_own/repeat_generic.ax
- tests/ui/array_repeat_own/repeat_mut_view.ax

STATUS: COMPLETE round=1
