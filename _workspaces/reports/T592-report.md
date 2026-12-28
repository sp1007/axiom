# T592 Report — Overloaded operator result type for generic impls

STATUS: COMPLETE round=0

## Summary
- Added `tc_check_op_trait_binary` in `compiler/types/check/calls.ax` to instantiate overloaded binary operator methods using the same path as ordinary method calls (`Self`, impl type parameters, method generic parameters, and associated types), unify the RHS operand against the instantiated parameter type (auto-borrowing to the pointee when the parameter expects `view<T>` / `mut_view<T>` and the RHS operand is passed by value), and run generic trait bound checks at the operator site.
- Updated `check_binary` in `compiler/types/check/coercion.ax` (`expr_methods` branch) to delegate to `tc_check_op_trait_binary` instead of returning the uninstantiated `ret_type` of the method item.
- Updated `mb_build_op_trait_binary` in `compiler/mir/lower/rvalues.ax` (taking `expr: *mut HirExpr`, importing `StrInterner` and the monomorphization helpers) to monomorphize generic operator methods, normalize `Self` / associated types, and use the instantiated `ret_ty` (aligned with `mb_expr_ty(expr)` for non-comparison operators) for destinations and temporaries.
- Added runtime test `tests/run/operator_generic/generic_ops.ax` (covering `a + b`, `a + b + c`, discarded result, operator inside a generic function, field access on result, `==` and `<` on a generic type, each compared with the method-call form and exact `drop` lines) and UI tests `tests/ui/operator_generic/{rhs_mismatch_generic,rhs_mismatch_prim,bound_not_copy}.ax`.

## Files changed
- compiler/types/check/calls.ax
- compiler/types/check/coercion.ax
- compiler/mir/lower/rvalues.ax
- tests/run/operator_generic/generic_ops.ax
- tests/ui/operator_generic/rhs_mismatch_generic.ax
- tests/ui/operator_generic/rhs_mismatch_prim.ax
- tests/ui/operator_generic/bound_not_copy.ax

## Verification (impl, inside `build-snap-T592/`)
- Stage-3 build: `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 6ea47a1bf5095494638354d4583903f76789c133878838ba75c4bb84e29ecafa (7351808 bytes)`, `STAGE0-GUARD OK: axiomc1 and B produced byte-identical .exe on 7 smoke program(s) (O1, incl. Xin chào thế giới)`.
- `axtest.py --compiler build/axiomc2.exe run/copy_generic run/assoc_projection ui/operator_generic`: **PASS** (78/78; `WEAK-NATIVE 0`).
- `axtest.py --compiler build/axiomc2.exe run/operator_generic`: **3/3 PASS** (interp, native, native-O1; `WEAK-NATIVE 0`) after replacing `Ordering == Ordering` in the test's method-call baseline with `match`.
- `tools/memgate.py --compiler build/axiomc2.exe --corpus small --milestone M2`: **MEMGATE PASS (5 workload(s))** (`b1_hello_O0` 9.7 MB, `b1_hello_O1` 9.8 MB, `b2_json_fmt_O1` 35.7 MB, `b3_intrinsic_ops_O1` 56.6 MB, `b4_gen_large_O1` 49.5 MB).
- `tools/archcheck.py`: **296 files scanned, 0 violations**.
- `axtest.py --compiler build/axiomc2.exe --smoke`: **58/58 PASS** (`WEAK-NATIVE 0`).
- `taskctl.py changes T592`: **exit 0** (7 changed files + report).
- Note: Full `taskgate.py` is intentionally deferred to QA per `AGENTS.md`.
- Note: Reduced stage-1 bundle hit stub `#00457` and automatically fell back to the complete stage-1 bundle cleanly.
