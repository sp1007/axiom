# T558s report (impl round 1)

## Summary
Array destructuring patterns end to end: frontend (PAT_ARRAY/HIR_PAT_ARRAY, parser `[p, .., q]` max one `..`, resolve, typeck `[N]T`, exhaustiveness, dumps), MIR pattern lowering (declare/test/guard/bind, prefix front suffix back, rest binds nothing, const-index projection marked MIR_PAT_INDEX_TEMP), constant-index partial-move tracking in drop elaboration + own checker (per-element drop flags, path-tree children, user `a[0]` move still AX_MOVE_OUT_OF_PLACE), fmt printer/verify for array patterns, AX_MOVE_OUT_OF_PLACE help suggests `let [x, y] = a`. Wildcard/rest elements drop exactly once via scrutinee remainder.

## Verification (round 1, Linux, -j2, snapshot build-snap-T558s)
- FIXED-POINT (O1) OK bc0f3377b3327e9b (seeded B==C).
- Targeted axtest array_pattern array_move: TOTAL 68 PASS 64 FAIL 0 SKIP 4 (windows-only unwind native legs), WEAK-NATIVE 0.
- Smoke: TOTAL 59 PASS 54 FAIL 0 SKIP 5. archcheck 512 files 0 violations.
- axiom0_parse_check --root build-snap-T558s: OK.
- Not verified on Linux: windows-only legs, full taskgate (QA).

## Files changed
- _workspaces/reports/T558s-report.md
- compiler/fmt/printer/mod.ax
- compiler/fmt/verify/mod.ax
- compiler/hir/hir.ax
- compiler/hir/lower.ax
- compiler/mir/drop.ax
- compiler/mir/lower/patterns.ax
- compiler/mir/lower/places.ax
- compiler/own/init.ax
- compiler/own/unsafe.ax
- compiler/resolve/resolver.ax
- compiler/syntax/ast.ax
- compiler/syntax/parse.ax
- compiler/types/check/exprs.ax
- compiler/types/check/patterns.ax
- compiler/types/check/thir_emit.ax
- compiler/types/exhaust.ax
- tests/run/array_pattern/async_await.ax
- tests/run/array_pattern/basic.ax
- tests/run/array_pattern/box_elems.ax
- tests/run/array_pattern/control.ax
- tests/run/array_pattern/drops.ax
- tests/run/array_pattern/unwind.ax
- tests/ui/array_move/async_call_arg_err.ax
- tests/ui/array_move/async_closure_call_err.ax
- tests/ui/array_move/async_closure_move_err.ax
- tests/ui/array_move/async_const_index_err.ax
- tests/ui/array_move/async_elem_field_err.ax
- tests/ui/array_move/async_pattern_err.ax
- tests/ui/array_move/async_var_index_err.ax
- tests/ui/array_move/box_elem_err.ax
- tests/ui/array_move/call_arg_err.ax
- tests/ui/array_move/closure_call_once_err.ax
- tests/ui/array_move/closure_move_err.ax
- tests/ui/array_move/const_index_err.ax
- tests/ui/array_move/elem_field_err.ax
- tests/ui/array_move/pattern_let_err.ax
- tests/ui/array_move/pattern_match_err.ax
- tests/ui/array_move/qa_closure_body_index_move_err.ax
- tests/ui/array_move/qa_nested_array_move_err.ax
- tests/ui/array_move/qa_struct_array_elem_err.ax
- tests/ui/array_move/var_index_err.ax
- tests/ui/array_pattern/dup_binding_err.ax
- tests/ui/array_pattern/dup_rest_err.ax
- tests/ui/array_pattern/length_long_err.ax
- tests/ui/array_pattern/length_short_err.ax
- tests/ui/array_pattern/non_array_err.ax
- tests/ui/array_pattern/non_exhaustive_err.ax
- tests/ui/array_pattern/refutable_let_err.ax
- tests/ui/array_pattern/rest_too_long_err.ax
- tests/windows-only.list

STATUS: COMPLETE round=1
