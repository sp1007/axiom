# T428n Report — Struct-like enum variants can be constructed and matched

## Root cause
1. **`compiler/mir/builder.ax` : the rvalue builder (the function that holds the `HIR_EXPR_STRUCT` aggregate branch).**
   Typeck records the variant index in `expr_variants` for a struct-like variant literal `E.S { .. }` (the
   `HIR_EXPR_STRUCT` branch reads it to choose the variant's field list). An earlier "enum variant constructor"
   shortcut in the same function fires on *any* expression that has a variant index below 256. That shortcut collects
   operands from call args, which a struct literal does not have. So the literal became `aggregate(variant#k, [])`
   with no operands, and the verifier rejected it (`verify_check_aggregate_rvalue`, message 21: "enum aggregate
   variant field count mismatch"). The `HIR_EXPR_STRUCT` branch already does the right thing: operands go in
   declaration order (`mb_find_enum_variant_field_index`) and are evaluated in written order, with the T428j/T428o
   spill rules. It was never reached.
2. **`compiler/hir/lower.ax` : `lower_expr`, `EXPR_STRUCT` case.** This is the shorthand rule the task requires
   ("shorthand `E.S { x, y }` … follow the struct-literal rules"). The parser leaves `AstFieldInit.expr` null for the
   shorthand `name`. The resolver binds the field-init node itself to the named value, but lowering copied the null
   expr into HIR. Downstream, typeck skipped the field, and MIR read an uninitialised operand. This broke plain
   structs too: `P { x, y }` gave `AX_VERIFY_TYPE_MISMATCH "struct aggregate field type mismatch"`, and the variant
   case gave `AX_INIT_USE_UNINIT`.

## Fix
- `builder.ax`: the variant-constructor shortcut now skips `ek == HIR_EXPR_STRUCT`, so struct-like variant literals
  reach the `HIR_EXPR_STRUCT` aggregate branch. There is a one-line guard and a comment.
- `lower.ax`: a shorthand field init is lowered to an `HIR_EXPR_PATH` whose symbol is the one the resolver bound to
  the field-init node (`get_symbol(.., f as usize)`), plus `lower_path_domain`. `S { x }` is now exactly
  `S { x: x }` for typeck, ownership and MIR. An unresolved shorthand still gives the resolver's `AX_NAME_UNRESOLVED`.
- `verifier.ax` and `typeck.ax` were not changed. The verifier check is correct, and typeck already gave the
  struct-literal diagnostics (`AX_TYPE_MISSING_FIELD`, `AX_TYPE_UNKNOWN_FIELD`, `AX_TYPE_DUPLICATE_FIELD`) for
  variants.

## Tests (`tests/run/enum_struct_variant/`, run tests in interp + native + native-O1, exact `// stdout:`)
- `construct_basic.ax`: the task's repro, fields in declaration order, in reversed order, and by shorthand, beside
  unit and tuple variants.
- `eval_order.ax`: field initialisers run in written order (side-effect trace), and operands land in declaration
  order (AXS-SEM-040).
- `mixed_layout.ax`: `P { a: u8, b: i64, c: u16 }` (padding), nested in a struct and in an array, passed by value,
  and returned from a function.
- `patterns.ax`: full, partial (`..`), nested (`Out.Box { inner: In.Pt { x, y }, k }`), and literal-field patterns.
- `drop_field.ax`: a variant with a `Drop` field. The guard drops exactly once at scope end, after a by-value move
  into a callee, and at the end of `main`.
- `self_assign.ax`: restores the struct-variant case T428j removed from `agg_self_assign/enum_payload.ax`
  (`e = E.S { x: match e {..}, y: match e {..} }`, the reversed-order form, and a variant nested in a self-reading
  struct literal).
- `field_shorthand.ax`: shorthand for a plain struct and for a variant, mixed with `name: expr`, and moving a
  non-Copy local through shorthand (dropped once).
- UI tests: `missing_field_ui.ax` (`AX_TYPE_MISSING_FIELD`), `unknown_field_ui.ax` (`AX_TYPE_UNKNOWN_FIELD`,
  `AX_TYPE_DUPLICATE_FIELD`), `shorthand_unresolved_ui.ax` (`AX_NAME_UNRESOLVED`). In each case the struct-literal
  diagnostic appears, not a verifier error.

Before the fix (HEAD compiler), every run test failed with `AX_VERIFY_TYPE_MISMATCH`. With only the builder fix,
`construct_basic` failed on the shorthand (`AX_INIT_USE_UNINIT`), which led to finding root cause 2.

## Build & verification (`build-snap-T428n/`, HEAD 3bf8e18e + this change set)
- `python tools/build_axiomc.py --out build --root . --stage 3 --opt both`:
  - `FIXED-POINT (O1) OK`: `991dfeaa4d2e2a24…`
  - `FIXED-POINT (O0) OK`: `208e167df5b7c081…`
  - `STAGE0-GUARD OK`
- Task tests: `axtest --filter run/enum_struct_variant --compiler build/axiomc2.exe --no-cache -j 2` gives
  `TOTAL 24 PASS 24 FAIL 0`, `WEAK-NATIVE 0`.
- Taskgate: `tools/taskgate.py --task T428n --changed @… --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2`
  - axtest: `TOTAL 426 PASS 422 FAIL 2 SKIP 2`; archcheck clean; smoke-check OK; WEAK-NATIVE 0 in own/changed tests.
  - The 2 failures are not caused by this change:
    - `selfhost/own_mir_verify/bundles_current.test`: **pre-existing harness defect at HEAD.** Commit 3bf8e18e
      (T428b accept) committed `tests/selfhost/own_mir_verify/qa_own_mir_diff_native.ax` as an empty file (−104204
      lines). Its generator `gen_own_mir_verify_tests.py` extracts `CASE_DATA` from that same bundle (or from
      `qa_own_mir_diff_build_b.ax`, which does not exist). So it can no longer regenerate, and `taskctl snapshot`
      reports "BUNDLES FAILED" for every task. The generator does not read the compiler modules changed here. The main
      tree has an uncommitted, restored copy of that bundle, which belongs to the orchestrator or another task. I did
      not touch it. Follow-up for the orchestrator: restore the bundle from 3bf8e18e^ (or make the generator not
      depend on its own output), and check why `accept` committed an empty generated file.
    - `selfhost/typeck_traits/bundles_current.test`: transient. A rerun in the same snapshot with the same compiler at
      `-j 2` passed (`TOTAL 1 PASS 1`). It was probably contention during the gate run, where the O0/O1 build and
      other tasks were sharing the machine.

## Design notes
- Shorthand lowering uses the resolver's existing node binding and does not add parser nodes, because `parse.ax` is
  outside this task's locks and the resolver already binds the field-init node. The HIR dump of a shorthand now shows
  `(FieldInit "x" (ExprPath @n))`. No checked-in HIR or THIR golden contains a shorthand literal; the AST and
  resolved goldens are unchanged.
- `..base` (functional update) is not implemented for struct literals at all; there is no HIR field for it. So the
  "`..` base forms" part of the task's scope applies only to patterns (`E.S { x, .. }`), which are covered.

## Files changed
- compiler/mir/builder.ax
- compiler/hir/lower.ax
- tests/run/enum_struct_variant/construct_basic.ax
- tests/run/enum_struct_variant/eval_order.ax
- tests/run/enum_struct_variant/mixed_layout.ax
- tests/run/enum_struct_variant/patterns.ax
- tests/run/enum_struct_variant/drop_field.ax
- tests/run/enum_struct_variant/self_assign.ax
- tests/run/enum_struct_variant/missing_field_ui.ax
- tests/run/enum_struct_variant/unknown_field_ui.ax
- tests/run/enum_struct_variant/field_shorthand.ax
- tests/run/enum_struct_variant/shorthand_unresolved_ui.ax

STATUS: COMPLETE round=0
