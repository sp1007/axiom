# T599h — Or-patterns may bind names; struct fields may be separated by line breaks

## Summary
- Resolver (`resolve_pat_inner`): alternatives are now resolved one at a time
  (the `next` chain is detached and restored; before, the first call walked
  every alternative, so the second binding of a name was a duplicate). A later
  alternative binds the **same symbol** as the first (`or_base` env threaded
  through nested patterns, including nested or-patterns and struct shorthand
  fields); a `mut` mismatch is `AX_NAME_OR_PATTERN_MISMATCH`. Missing/extra
  names keep the existing mismatch diagnostic at the alternative's span; a
  real duplicate inside one alternative is still
  `AX_NAME_DUPLICATE_BINDING`.
- Type checker (`check_pat_mode` binding case): because every alternative
  binds one symbol, a later alternative whose type differs from the first is
  `AX_NAME_OR_PATTERN_MISMATCH` at that binding; the variable state is pushed
  once.
- HIR lowering: a binding pattern now carries its name in `path.name`
  (including struct shorthand), which the MIR or-local machinery keys on.
  No AST/HIR/MIR shape change, so `tests/conformance/p15` was not required.
- Parser (AXS-GRM-016): `consume_brace_sep` accepts a comma (even at the
  start of a line) or a line break before a token that can start the next
  element, in struct fields, enum variants (incl. variant struct fields),
  struct literals, struct patterns and `use` groups. The element-start
  restriction matters: a misread struct literal in a `while` header
  (`while j < 2 * u.cap { unsafe { ... } }`) otherwise loops forever on the
  body token — found by self-build hanging, fixed and covered by the
  fixed-point build itself. `parse_use_dotted_name_into` now stops before
  `.{`, so use groups parse at all.
- Formatter: no change needed; fmt targeted tests pass, and the comment
  between line-separated fields is in the parse test. Canonical output for
  line-separated lists was not separately verified (no fmt CLI in axiomc).

## Verification (snapshot build-snap-T599h, Linux, -j 2)
- `build_axiomc.py --stage 3`: FIXED-POINT (O1) OK,
  sha256 `e7209d780ee95677…` (axiomc2_O1 == axiomc3_O1).
- Targeted: `or_pattern_bind` + `parse/line_separated` TOTAL 15 PASS 15
  (run basic/wide in interp, native, native-O1 with exact stdout and drop
  counts; 20 alternatives, 20 names; ui missing/extra/other-type/duplicate/
  non-exhaustive; parse golden struct/enum/literal/pattern/use with commas,
  line breaks, mixed, comma at line start). Golden `.ast` files are new,
  blessed with `--bless` and reviewed.
- Broader targeted: `run/pattern`, `run/match_view`, `ui/array_pattern`,
  `ui/cfg` TOTAL 102 PASS 102 (WEAK-NATIVE 12 in pre-existing tests, none
  in this task's). `fmt` TOTAL 94 PASS 80 SKIP 14 windows-only (not PASS).
- Smoke: TOTAL 59 PASS 54 FAIL 0 SKIP 5 windows-only.
- `archcheck.py`: 519 files, 0 violations.
- `axiom0_parse_check.py --root build-snap-T599h`: AXIOM0-PARSE OK.
- Not verified: Windows leg, full taskgate (QA), STAGE0-GUARD, formatter
  canonical output for the new spellings. No old test, golden, baseline or
  threshold was changed; no windows-only entry added.

## Files changed
- compiler/hir/lower.ax
- compiler/resolve/resolver.ax
- compiler/syntax/parse.ax
- compiler/types/check/patterns.ax
- tests/run/or_pattern_bind/basic.ax
- tests/run/or_pattern_bind/wide.ax
- tests/ui/or_pattern_bind/missing_name_err.ax
- tests/ui/or_pattern_bind/extra_name_err.ax
- tests/ui/or_pattern_bind/other_type_err.ax
- tests/ui/or_pattern_bind/dup_in_alternative_err.ax
- tests/ui/or_pattern_bind/non_exhaustive_err.ax
- tests/parse/line_separated/struct_fields.ax
- tests/parse/line_separated/struct_fields.ast
- tests/parse/line_separated/enum_variants.ax
- tests/parse/line_separated/enum_variants.ast
- tests/parse/line_separated/struct_literal_pattern.ax
- tests/parse/line_separated/struct_literal_pattern.ast
- tests/parse/line_separated/use_groups.ax
- tests/parse/line_separated/use_groups.ast
- _workspaces/reports/T599h-report.md

STATUS: COMPLETE round=0
