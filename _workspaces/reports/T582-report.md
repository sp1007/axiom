# T582 report: formatter prints the `if comptime` marker, verifier checks it

## Summary
- `compiler/fmt/printer/mod.ax` (`EXPR_IF` branch): a node with `is_comptime_if` prints `if comptime <cond> ...`.
  The marker is appended to the `if ` keyword doc, so it also covers the `else if comptime` chain (the else
  branch recurses through the same code), the inline `if c { a } else { b }` expression form and the multi-line
  form. No line break is ever emitted between `comptime` and the condition (ADR-0062 D1a).
- For a marked node the condition is printed as written (parentheses are NOT stripped). For unmarked nodes the
  existing `fmt_unwrap_paren` behaviour is untouched. Reason: stripping `comptime ({ .. })` would produce
  `if comptime { .. } { .. }`, which re-parses as the unmarked block-condition form (meaning change).
- Block-condition form `if comptime { true } { 1 } else { 2 }` is unmarked and prints exactly as before.
- `compiler/fmt/verify/mod.ax` (`eq_expr`, `EXPR_IF`): returns "not equivalent" when `is_comptime_if` differs
  (dropped, added or moved marker), reported through the existing `AST_MISMATCH` path.
- `tools/affected_map.txt`: `compiler/fmt` now also maps to `tests/fmt` (the file was in `paths:`).

## Tests (tests/fmt/if_comptime)
`if_comptime.test` runs `if_comptime_oracle.py`, which bundles lex/syntax/fmt.cst/printer/verify with
`if_comptime_probe.ax.in` and runs the probe under `--interp`, native `-O0`, `-O1`, `-O2` with `--verify-each`;
each run must print exactly the expected stdout (compared byte for byte, no exit-0-only check).
Data files use `.ax.in` / `.ax.out` so the test runner does not discover them as tests.
- `cases/*` (10): input formatted with the full gate (`fmt_format_and_verify`: re-parse, comment
  conservation, AST equivalence incl. marker, idempotence = format twice equals once), output equals the golden:
  paren form, no-paren form, paren spelling kept (`((x))`, `({ true })`), `else if comptime` chain (marked, marked,
  plain else, plus no-paren link), marked inside then and else of a marked `if`, marked `if` as expression value,
  line break after `comptime` (collapsed), block-condition unmarked, unmarked forms (`if`, `if let`, `else if`,
  inline value `if`), marked after unmarked chain and vice versa.
- `pairs/*` (6): verifier on two sources: dropped marker, added marker, moved marker, dropped marker inside an
  else chain are `ast-mismatch`; reformatted same marker and block-condition reformat are `ok`.

## Results (build-T582, snapshot-equivalent of HEAD + my files; main-tree dirty files of other tasks excluded)
- `axtest.py --no-cache -j 2 fmt/if_comptime run/fmt_engine run/fmt_cli conformance/p19/e19_2_formatter`:
  TOTAL 34 PASS 34 FAIL 0 (existing suites unchanged and passing).
- `tools/axtest_affected.py --check-map`: MAP-CHECK OK.
- `build_axiomc.py --stage 3 --opt both`: FIXED-POINT O1 OK, FIXED-POINT O0 OK, STAGE0-GUARD OK.
- Baseline check: with the HEAD printer and verifier the same inputs give `status=ok` but the output DROPS
  `comptime` (verifier blind); the unmarked goldens (`unmarked_forms_unchanged`, `block_condition_unmarked`)
  are byte-identical to the HEAD output.

## Mutation proof
1. Printer forced to drop the marker (`let is_ct_if: bool = false;`): the probe prints
   `=== <case> status=ast-mismatch` with empty output for 7 of 10 cases (all marked ones); the oracle FAILS on
   the very first line via the verifier (`expected '=== paren_form status=ok' got '... status=ast-mismatch'`);
   unmarked cases stay `ok`. Restored afterwards.
2. Verifier marker comparison replaced by `if false`: all 4 `pair[...]` mismatch cases print `status=ok`
   instead of `ast-mismatch`; the oracle FAILS (`line 194: expected 'pair[dropped_marker] status=ast-mismatch'
   got 'pair[dropped_marker] status=ok'`). Restored afterwards (both files byte-identical to the main tree).

## Spec deviations / questions
- Condition spelling: "keep the spelling the author wrote" is implemented for marked nodes only (see Summary);
  unmarked `if (c)` still prints `if c` as before.

## Notes
- Gate is expected to run the fmt suites in its own snapshot; this task changes no generated bundles.
- `build-T582/` is left in the repo root (git-ignored) for the gate/accept cleanup.

## Files changed
- compiler/fmt/printer/mod.ax
- compiler/fmt/verify/mod.ax
- tools/affected_map.txt
- tests/smoke.list
- tests/fmt/if_comptime/if_comptime.test
- tests/fmt/if_comptime/if_comptime_oracle.py
- tests/fmt/if_comptime/if_comptime_probe.ax.in
- tests/fmt/if_comptime/cases/block_condition_unmarked.ax.in
- tests/fmt/if_comptime/cases/block_condition_unmarked.ax.out
- tests/fmt/if_comptime/cases/else_if_chain.ax.in
- tests/fmt/if_comptime/cases/else_if_chain.ax.out
- tests/fmt/if_comptime/cases/expression_value.ax.in
- tests/fmt/if_comptime/cases/expression_value.ax.out
- tests/fmt/if_comptime/cases/line_break_after_comptime.ax.in
- tests/fmt/if_comptime/cases/line_break_after_comptime.ax.out
- tests/fmt/if_comptime/cases/marked_after_unmarked_chain.ax.in
- tests/fmt/if_comptime/cases/marked_after_unmarked_chain.ax.out
- tests/fmt/if_comptime/cases/nested_in_then_and_else.ax.in
- tests/fmt/if_comptime/cases/nested_in_then_and_else.ax.out
- tests/fmt/if_comptime/cases/no_paren_form.ax.in
- tests/fmt/if_comptime/cases/no_paren_form.ax.out
- tests/fmt/if_comptime/cases/paren_cond_spelling_kept.ax.in
- tests/fmt/if_comptime/cases/paren_cond_spelling_kept.ax.out
- tests/fmt/if_comptime/cases/paren_form.ax.in
- tests/fmt/if_comptime/cases/paren_form.ax.out
- tests/fmt/if_comptime/cases/unmarked_forms_unchanged.ax.in
- tests/fmt/if_comptime/cases/unmarked_forms_unchanged.ax.out
- tests/fmt/if_comptime/pairs/added_marker.a.ax.in
- tests/fmt/if_comptime/pairs/added_marker.b.ax.in
- tests/fmt/if_comptime/pairs/added_marker.expect
- tests/fmt/if_comptime/pairs/block_condition_unchanged.a.ax.in
- tests/fmt/if_comptime/pairs/block_condition_unchanged.b.ax.in
- tests/fmt/if_comptime/pairs/block_condition_unchanged.expect
- tests/fmt/if_comptime/pairs/dropped_marker.a.ax.in
- tests/fmt/if_comptime/pairs/dropped_marker.b.ax.in
- tests/fmt/if_comptime/pairs/dropped_marker.expect
- tests/fmt/if_comptime/pairs/dropped_marker_in_else_chain.a.ax.in
- tests/fmt/if_comptime/pairs/dropped_marker_in_else_chain.b.ax.in
- tests/fmt/if_comptime/pairs/dropped_marker_in_else_chain.expect
- tests/fmt/if_comptime/pairs/moved_marker.a.ax.in
- tests/fmt/if_comptime/pairs/moved_marker.b.ax.in
- tests/fmt/if_comptime/pairs/moved_marker.expect
- tests/fmt/if_comptime/pairs/same_marker_reformatted.a.ax.in
- tests/fmt/if_comptime/pairs/same_marker_reformatted.b.ax.in
- tests/fmt/if_comptime/pairs/same_marker_reformatted.expect
- _workspaces/reports/T582-report.md

STATUS: COMPLETE round=0

## Fix round 1

QA gate round 0 (FAIL) found one issue: the new top-level group `tests/fmt` had no pool in `tests/smoke.list` (`axtest.py --smoke --check` reported SMOKE-CHECK NEW-GROUP). Fix applied by the orchestrator: added `pool fmt: fmt/if_comptime/if_comptime.test` to `tests/smoke.list` (file added to the task paths; verified SMOKE-CHECK OK by the QA gate in the snapshot). No other file changed.

STATUS: COMPLETE round=1
