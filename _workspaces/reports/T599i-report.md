# T599i — E14.6 array pattern compile time

## What was slow
Measured on this VM before the change (`build -O0`, review program shape):
N=200 own 0.17 s, N=400 own 1.03 s, N=800 total 16.4 s of which `mir_drop`
6.1 s twice (check + build) and `frame` 3.6 s. Three causes:
- every element of a partially moved array became its own partial-move leaf
  with its own drop flag local and flag-init statement;
- projection comparisons resolved a constant index by scanning the whole
  body (`drop_local_const_int`) on every call;
- array drop expansion emitted one block per element, each gated by a scan
  of all leaves.

## Change
- `compiler/mir/drop.ax`: a large array (length > 32) in the partial-move
  flag tree is cut into pieces. Elements some place of the body singles out
  (pattern binding, store, drop, borrow — collected once per body) keep
  their own subtree; the elements between them stay together as one range
  leaf with one flag. A pattern naming k elements needs about k + 1 pieces
  whatever N is. A range drops through a loop over a counter local holding
  the next index, advanced before each element drop, so unwinding out of an
  element drop and re-entering through the cleanup chain resumes with the
  following element (verified in interp with a panicking element drop).
  Drop order is unchanged (remainder first-to-last, then bindings in reverse
  declaration order — pinned by `pieces_big.ax`, whose expectations were
  measured with the pre-change compiler). A large array with no
  partial-move leaves under it also drops through one loop instead of one
  block per element.
- Pieces are off in a lowered `async`/`gen` body and in
  `mir_drop_sub_leaf_counts`: the cancellation glue walks the type alone and
  cannot know which elements the poll body singled out, so those bodies keep
  the per-element tree their state layout was built from. A large array
  pattern live across an await therefore still pays per element; that is the
  one shape this task does not speed up.
- Constant indices are encoded in the projection itself (`field_idx` =
  index + 1, 0 = unknown) by array-pattern lowering
  (`compiler/mir/lower/places.ax`), leaf places and array drop expansion,
  so `mir_proj_const_index` is O(1). Only a user constant index (`a[0]`)
  still resolves through the body scan.
- Counter locals are non-`mut` temps: the drop-flag verifier finds the
  whole-local bool flags by skipping non-mut temps at the tail of locals.

## Tests
- `tests/perf/array_pattern/array_pattern_perf.py` (+ `.test`): `[x, ..]`,
  `[.., x]`, `[a, .., b]` on `[20000]R`, `build -O0`, best of two samples
  each under 2 s. Measured here: 0.011–0.038 s per compile.
- `tests/run/array_pattern/pieces_big.ax`: drop counts and order for the
  three shapes on `[100]R`, including the move on one path only.
- `tests/run/array_pattern/pieces_unwind.ax`: unwind after destructuring a
  `[100]R` drops every element once; `// target: x86_64-windows` because
  `--panic unwind` is not supported on x86_64-linux yet (same reason the
  existing `unwind.ax` is windows-only). Its interp mode runs here.

## Verification (snapshot `build-snap-T599i`, Linux, `-j 2`)
- `build_axiomc.py --stage 2`: `FIXED-POINT (O1) OK`
  sha256 `22f7a205b74e7022…`.
- Targeted `run/array_pattern` + `perf/array_pattern`: TOTAL 37 PASS 33
  FAIL 0 SKIP 4 (windows-only unwind native legs), WEAK-NATIVE 0.
- Targeted `run/drop run/own run/async run/gen`: TOTAL 668 PASS 624 FAIL 0
  SKIP 44 (windows-only), WEAK-NATIVE 0.
- Smoke: TOTAL 59 PASS 54 FAIL 0 SKIP 5. archcheck: 519 files, 0 violations.
- `axiom0_parse_check.py --root build-snap-T599i`: OK.
- `harness_check.py`: only the 3 pre-existing problems (T559y/T559z
  Acceptance, hooksPath).
- Adversarial programs run interp/native/native-O1: struct-field array,
  enum-variant array, reassign whole array after a pattern and pattern
  again, guard failure with a second arm, pattern in a loop, nested
  `[[x, ..], ..]` and aggregate-element patterns (compile), panicking
  element drop mid-range under `--panic unwind` (interp).

## Not verified
- Windows native legs (unwind) — CI decides.
- Full taskgate — QA stage.
- Pre-existing, not touched: native code segfaults for
  `SEQ[NSEQ] = …` (static array indexed by a static) inside `Drop`, also
  with the seed compiler; `pieces_big.ax` copies the index to a local first.

## Files changed
- compiler/mir/drop.ax
- compiler/mir/lower/places.ax
- tests/perf/array_pattern/array_pattern_perf.py
- tests/perf/array_pattern/array_pattern_perf.test
- tests/run/array_pattern/pieces_big.ax
- tests/run/array_pattern/pieces_unwind.ax

STATUS: COMPLETE round=0
