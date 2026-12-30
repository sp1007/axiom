# T558w report

## Summary
Fixed both T558s regressions from the review of the first Muse batch:
1. Exhaustiveness: array columns are specialised keeping only the element
   columns some pattern restricts (`ex_useful_array_ctor` /
   `ex_array_pat_indices` in `compiler/types/exhaust.ax`). With no array
   pattern the array is opaque (no columns), so a `[131072]u8` field no
   longer becomes 131072 columns and hits the work limit
   (`AX_PAT_NON_EXHAUSTIVE` on correct programs). With `[first, .., last]`
   on a huge array it is two columns.
2. Help text: `own_report_move_out_of_view` only suggests
   `let [x, y] = a` when the place goes through an array index
   (`own_place_indexed`); struct-field and `*p` moves get the original help.

New tests: `large_array_field.ax` (array pattern on a small array next to a
`[131072]u8` field, match through `view<Frame>`), `big_rest.ax`
(`let [first, .., last] = big` on `[65536]u8`, native build 0.04 s).

## Verification (snapshot build-snap-T558w, Linux, python3 -j2)
Compiler built directly with the seed (`build/axiomc build <bundle> -O0
--low-memory`, 63 s) because `build_axiomc.py` heavy stages wait up to
10 min each for RAM this VM does not have free.
- Targeted axtest `array_pattern move_out_view
  agg_arg_copies/struct_with_array_field derive_bodies/qa_derive_edges
  interp_big_args`: TOTAL 86 PASS 82 FAIL 0 SKIP 4 windows-only,
  WEAK-NATIVE 0. The 6 CI-red files pass unchanged; T558s tests stay green.
- Smoke: TOTAL 59 PASS 54 FAIL 0 SKIP 5.
- archcheck: 512 files, 0 violations.
- `tools/axiom0_parse_check.py --root build-snap-T558w`: AXIOM0-PARSE OK.

## Not verified here
- Full `ci_hosted.py` Linux subset (4598 ids): started, stopped after
  ~8 min with RAM exhausted; QA gate / CI must run it to exit 0.
- FIXED-POINT (O1) and full taskgate: QA gate.
- Windows legs (4 windows-only skips in targeted run): CI Windows.

## Files changed
- compiler/types/exhaust.ax
- compiler/own/init.ax
- tests/run/array_pattern/large_array_field.ax
- tests/run/array_pattern/big_rest.ax
- _workspaces/reports/T558w-report.md
- _workspaces/tasks/doing/T558w-e14-2-array-pattern-regressions-exhaustiveness-help.md

STATUS: COMPLETE round=0
