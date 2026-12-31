# T682a — `@cfg` on match arms, struct literal fields, tuple struct fields

## Summary
The three remaining legal `@cfg` places of SPEC-88 AXS-XCMP-016 now parse,
validate and prune before name resolution:

- `AstMatchArm`, `AstFieldInit` and `AstType` gained an `attrs` field
  (zeroed by the existing arena allocators; on `AstType` it is only set for
  tuple struct / tuple variant fields, null elsewhere).
- Parser: attributes before a match arm pattern, before a struct literal
  field name, and before each tuple field type (`parse_tuple_field_list`,
  used for tuple structs and tuple variants; plain type lists unchanged).
- `compiler/hir/cfg`: match arms and field initializers are pruned in
  `walk_expr` (guard/body/initializer of a pruned node still walked, so an
  invalid predicate inside an inactive arm is reported); tuple field types
  are pruned for items and variants. Exhaustiveness therefore sees only the
  surviving arms.
- Readers updated per the review's "For Muse" note: AST dump
  (`d_attr` in `d_type`, field-init and match-arm dump), `compiler/fmt`
  printer (attribute printed inline before the arm/field/tuple type, so
  `axiomc fmt` keeps it) and fmt verify (`eq_attrs` in `eq_type_list`,
  field-init and match-arm equivalence). Resolver/lower/derive only read the
  already-pruned lists; derive-generated nodes keep null attrs. No LSP code
  reads these three structs directly.

## Tests
New, in `tests/run/cfg_target` (the three review programs, both targets):
`match_arm_linux/windows`, `field_init_linux/windows`,
`tuple_field_linux/windows` (Linux keeps the `i64` field, Windows prunes it,
so the constructor arity differs per target).
New, in `tests/ui/cfg`: bad predicate at each of the three places
(`AX_NAME_INVALID_CFG_PREDICATE`) and a match that is only exhaustive with a
pruned wildcard arm (`AX_PAT_NON_EXHAUSTIVE` on Linux).

## Verification (snapshot `build-snap-T682a`, Linux, python3, -j 2)
- `build_axiomc.py --stage 3 --low-memory`: `FIXED-POINT (O1) OK`
  sha256 `65b6aca31bf0f27673fe10812cc77f401e4e0bd570bb5808e1434f99a186b474`.
- Targeted `axtest.py -j 2 cfg_target ui/cfg`: TOTAL 54, PASS 46, FAIL 0,
  SKIP 8, WEAK-NATIVE 0. The 8 skips are the native/native-O1 legs of the
  four `*_windows` tests ("no Windows runner" on Linux) — not PASS; their
  interp legs pass with the Windows target environment.
- Targeted `axtest.py -j 2 fmt_cli`: TOTAL 10, PASS 9, FAIL 0, SKIP 1
  (windows-only), WEAK-NATIVE 0.
- Smoke `axtest.py -j 2 --smoke`: TOTAL 59, PASS 54, FAIL 0, SKIP 5
  (windows-only), WEAK-NATIVE 0.
- `tools/archcheck.py`: 519 files, 0 violations.
- `tools/axiom0_parse_check.py --root build-snap-T682a`: AXIOM0-PARSE OK.
- AST dump (`inspect --emit=ast`) shows the `cfg` attr on the tuple field,
  match arm and field initializer.
- `harness_check.py`: only pre-existing problems (T559z Acceptance section,
  `core.hooksPath=/dev/null` environment).
- No old test changed, no windows-only/baseline/golden change.

## Not verified
- Windows native legs (no Windows runner here; CI decides).
- Full taskgate (QA stage).
- `axiomc fmt` end-to-end on the new positions: the fmt printer/verify are
  updated and `fmt_cli` passes, but no fixture was added under
  `tests/run/fmt_cli` because it is outside this task's paths.

## Files changed
- compiler/syntax/ast.ax
- compiler/syntax/parse.ax
- compiler/hir/cfg/mod.ax
- compiler/fmt/printer/mod.ax
- compiler/fmt/verify/mod.ax
- tests/run/cfg_target/match_arm_linux.ax
- tests/run/cfg_target/match_arm_windows.ax
- tests/run/cfg_target/field_init_linux.ax
- tests/run/cfg_target/field_init_windows.ax
- tests/run/cfg_target/tuple_field_linux.ax
- tests/run/cfg_target/tuple_field_windows.ax
- tests/ui/cfg/match_arm_bad_predicate_err.ax
- tests/ui/cfg/field_init_bad_predicate_err.ax
- tests/ui/cfg/tuple_field_bad_predicate_err.ax
- tests/ui/cfg/match_arm_pruned_exhaustive_err.ax
- _workspaces/reports/T682a-report.md

STATUS: COMPLETE round=0
