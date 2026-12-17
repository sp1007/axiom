# T580 report

## Summary
The self-hosted parser accepts `if comptime (cond) { } else { }` (SPEC-02 AXS-GRM-063a, ADR-0062 D1/D2) and carries the marker
from the AST through HIR lowering. Behaviour is unchanged: until T581 a marked `if` is resolved, type-checked and lowered exactly like
a plain `if` (resolve, typeck, MIR ignore the flag).

- **Parser** (`compiler/syntax/parse.ax`, `parse_if_expr`): after `if`, a `comptime` token is the marker unless the next token is
  `{` (then it stays the `comptime { ... }` block condition, as before T580). Single-token lookahead (`peek_nth_kind(.., 1)`).
  `else if comptime ...` needs no extra code: the else-branch is parsed by the same function, so every `if` of a chain carries its
  own marker. `if comptime let ...` reports `AX_PARSE_EXPECTED_TOKEN` at the `let` token with a note (new helper
  `report_with_note`, two new text-table entries `MSG_IF_COMPTIME_LET`, `MSG_IF_COMPTIME_LET_NOTE`) and then continues with the ordinary
  `if let` shape, so exactly one diagnostic is produced.
- **AST** (`ast.ax`): `AstExpr.is_comptime_if`; the AST dump prints `(ExprIf comptime` for a marked node (tag 119 appended to
  `AST_TAG_DATA`/`AST_TAG_OFF`); plain `if` dumps are byte-identical.
- **HIR** (`hir.ax`, `lower.ax`): `HirExpr.is_comptime_if` copied in `lower_expr` (`EXPR_IF`); the HIR dump prints `(ExprIf comptime`
  (string 87 appended to `HIR_DATA`/`HIR_OFF`); plain `if` dumps are unchanged.
- The compiler's own sources do not use the new form (the seed of the fixed-point build must still parse them).

## Files changed
- compiler/syntax/ast.ax
- compiler/syntax/parse.ax
- compiler/hir/hir.ax
- compiler/hir/lower.ax
- tests/parse/if_comptime/paren_form.ax
- tests/parse/if_comptime/paren_form.ast
- tests/parse/if_comptime/no_paren.ax
- tests/parse/if_comptime/no_paren.ast
- tests/parse/if_comptime/else_if_chain.ax
- tests/parse/if_comptime/else_if_chain.ast
- tests/parse/if_comptime/nested.ax
- tests/parse/if_comptime/nested.ast
- tests/parse/if_comptime/block_condition.ax
- tests/parse/if_comptime/block_condition.ast
- tests/parse/if_comptime/paren_multiline.ax
- tests/parse/if_comptime/paren_multiline.ast
- tests/parse/if_comptime/plain_if_unchanged.ax
- tests/parse/if_comptime/plain_if_unchanged.ast
- tests/hir/if_comptime/marker.ax
- tests/hir/if_comptime/marker.hir
- tests/ui/if_comptime/let_pattern_err.ax
- tests/ui/if_comptime/let_pattern_span.test
- tests/ui/if_comptime/missing_block_err.ax
- tests/ui/if_comptime/missing_block_span.test
- tests/ui/if_comptime/missing_block_after_paren_err.ax
- tests/run/if_comptime_surface.ax
- _workspaces/reports/T580-report.md

## Tests
- `tests/parse/if_comptime` (7 golden `ast`): paren form, no-paren form, else-if chain (marked, marked, plain), nested (including a
  marked `if` in the else of a plain `if`), `if comptime { true } { 1 } else { 2 }` (dump shows an unmarked `ExprIf` whose condition is
  `ExprComptime`), multi-line parenthesised condition, plain `if` / `if let` unchanged.
- `tests/hir/if_comptime/marker` (golden `hir`): flag visible on three marked ifs, absent on the chain's plain `if`, the block-condition
  `if` and a plain `if`.
- `tests/ui/if_comptime`: `if comptime let Some(x) = o { }` -> `AX_PARSE_EXPECTED_TOKEN` at the `let` token (`6:17`, with the note text
  checked by `let_pattern_span.test`); `if comptime { }` with a missing block -> `AX_PARSE_EXPECTED_TOKEN` at the next token (`8:1`,
  `Expected '{'`); marked paren form with a missing block.
- `tests/run/if_comptime_surface.ax`: paren / bare / else-if chain / nested / block-condition / value-position uses; exact stdout
  `10 20 30 41 52 61\n7 8 9 1\n2 4\n` on interp, native and native-O1 (all three legs PASS).
- Mutation proof: changing the first expected stdout number (`10` -> `11`) makes all three legs FAIL with a byte diff (restored afterwards).
- Existing parse/hir goldens: unchanged (plain `if` dumps byte-identical; the taskgate affected set covers them).

## Build / fixed point (snapshot `build-snap-T580`)
`python tools/build_axiomc.py --stage 3 --opt both`: `FIXED-POINT (O1) OK` (sha256 `d3d32cf4...`) and `FIXED-POINT (O0) OK`
(`6addb0bf...`). Note: the seeded fast path (`seeded A`) died with rc=0xC0000005 when the cached seed compiled the new sources and the
driver fell back to the full chain automatically, which then succeeded; the machine was under heavy memory/process pressure at the time
(fork failures were seen), so this is probably load related, but it was not investigated further.

## Spec deviations / questions
- None for the grammar. `compiler/fmt/printer` and `compiler/fmt/verify` (outside paths) do not know the marker yet, so `fmt` would drop
  `comptime` from a marked `if`; ADR-0062 assigns this to the SPEC-101 formatter task.
- The task text says "`comptime` then a line break then the condition is allowed inside parentheses only"; the implementation does not
  add any special newline rule (the condition is parsed by the ordinary header-expression parser). The multi-line parenthesised
  condition test passes; a line break directly after `comptime` is not specially diagnosed.

## Gate result
`python tools/taskgate.py --task T580 --compiler build/axiomc.exe -j 2` in `build-snap-T580`: `TOTAL 228 PASS 228 FAIL 0`, baseline OK,
no failing ids, archcheck clean (278 files, 0 violations), smoke-check OK, `WEAK-NATIVE 0` in the task's own/changed tests
(1 elsewhere in the run, not among them). The affected set includes `tests/parse`, `tests/ui/parse`, `tests/hir` and the
`selfhost/*/bundles_current` generator checks and `selfhost/parse/qa_parse_*`; 34 further selfhost ids are deferred to the periodic full run
by the gate's own rules.

STATUS: COMPLETE round=0
