# T551 — E14.1 — Comptime functions, blocks, const generics & comptime capability checking

STATUS: COMPLETE round=1

## Summary

Implemented surface syntax, AST/HIR lowering, name resolution, typechecking, and comptime sandbox capability verification for Comptime 2.0 (`SPEC-60 AXS-CTM-001..004`, `AXS-CTM-050`):

1. **Diagnostics (`compiler/diag/code.ax`)**:
   - Appended `AX_CTM_RUNTIME_CALL_FORBIDDEN` (`315`), `AX_CTM_NON_CONST_CAPTURE` (`316`), `AX_CTM_CAPABILITY_DENIED` (`317`), `AX_CTM_RESOURCE_ESCAPE` (`318`), `AX_CTM_NON_CONST_STATIC_INIT` (`319`), and `AX_CTM_STATIC_MOVE_FORBIDDEN` (`320`).
2. **AST, Parser, Resolver & HIR (`compiler/syntax/ast.ax`, `compiler/syntax/parse.ax`, `compiler/resolve/resolver.ax`, `compiler/hir/hir.ax`, `compiler/hir/lower.ax`)**:
   - Extended `AstGenericParam`/`HirGenericParam` with `is_const: bool` and `const_ty` to parse, resolve, and lower `<T, comptime N: usize>` / `<T, const N: usize>` generic parameters.
   - Extended `parse_generic_args` to accept compile-time constant expression arguments (`4`, `2 + 2`, `true`, `comptime { ... }`) using `parse_expr_prec(..., PREC_ADDITIVE)`.
   - Extended `AstParam`/`HirParam` and `parse_params` with `is_comptime: bool` for `comptime` function parameters (`fn scale(x: i32, comptime factor: i32) -> i32`).
   - Extended `is_item_keyword` to recognize `comptime fn` inside blocks as an item-in-block diagnostic while keeping `comptime { ... }` as an expression.
   - Extended `compiler/own/unsafe.ax` (`conc_extract_region`) to handle `HIR_EXPR_COMPTIME` alongside `HIR_EXPR_BLOCK`.
3. **Typechecking, Const Generic Normalization & Comptime Sandbox (`compiler/types/check/items.ax`, `compiler/types/typeck.ax`)**:
   - Bound `is_const` generic parameter symbols to their declared `const_ty` during item checking and normalized const generic arguments (including arithmetic expressions like `2 + 2` and named `const` items) to canonical `TypeId`s (`Matrix<i32, 4, 4> == Matrix<i32, 2 + 2, DIM>`).
   - Enforced `AX_CTM_RUNTIME_CALL_FORBIDDEN` when calling a `comptime fn` from a runtime expression context.
   - Enforced `AX_CTM_NON_CONST_CAPTURE` when a `comptime { ... }` block captures an enclosing runtime local or non-`comptime` parameter, or when a runtime local/parameter is passed to a `comptime` function parameter.
   - Enforced `AX_CTM_CAPABILITY_DENIED` inside `comptime` contexts for direct and transitive foreign `extern "C"` FFI calls, ambient OS capabilities (`std.fs.*`, `std.net.*`, `std.env.*`, `std.process.*`, `std.core.host.*`, `print`), and `unsafe` sandbox bypasses (`unsafe asm(...)`, `static mut`, `volatile_load`/`volatile_store`, non-zero integer-to-raw-pointer host address casts), while preserving `SPEC-53 §2.2` (`AX_SEC_AMBIENT_AUTHORITY_FORBIDDEN`) compatibility for `tests/ui/security_profiles/comptime_ambient_isolation_neg.ax`.
   - Compacted repetitive string comparisons in `sec_fn_direct_os_mask` and `sec_is_raw_ptr_intrinsic_name` via `sec_sv_in_csv`, saving ~160 `.text` relocations to stay comfortably under frozen `axiom0`'s 65,535 `.text` relocation cap (`STAGE0-GUARD OK`).
4. **Tests (`tests/ui/comptime/`)**:
   - Added 4 UI tests covering positive `comptime fn` / `comptime { ... }` / `comptime` params / const generics normalization / pure `unsafe`-in-comptime, negative runtime-call & non-const capture, negative capability sandbox denials, and negative `unsafe`-in-comptime sandbox boundaries.

## Verification

- **Stage-3 Fixed-Point Build** (`build-T551/out/axiomc2.exe` from clean `HEAD + T551` worktree):
  - `STAGE1 OK` (`39019008` bytes, `sha256=c230c3530f27aaf5`)
  - `FIXED-POINT (O1) OK`: `sha256(axiomc2_O1) == sha256(axiomc3_O1) == ef0a4059457a89505f79d65a30c957d12146eb80f299ed22ed3db7553b59b188` (`10527744` bytes)
  - `STAGE0-GUARD OK`: `axiomc1` and `B` produced byte-identical `.exe` on 6 smoke programs
- **Targeted `axtest.py`** (`--compiler build-T551/out/axiomc2.exe --exclude-requires axiom0-internal`):
  - `ui/comptime ui/security_profiles`: `TOTAL 31 PASS 30 FAIL 0 SKIP 1 XFAIL 0` (`WEAK-NATIVE 0`)
  - `--smoke`: `TOTAL 59 PASS 59 FAIL 0 SKIP 0 XFAIL 0`
- **Round 1 QA Fix Verification** (`--compiler build-snap-T551/build/axiomc2.exe`):
  - Updated `qa_edge_5.ax` golden AST and diagnostic expectations in `tests/selfhost/parse/qa_parse_qa_edge.ax.in` (`impl<T: A + B, const N: usize>` now parses cleanly as a const generic parameter, reducing `qa_edge_5.ax` errors from 19 to 14) and regenerated selfhost bundles (`python tools/gen_selfhost_bundles.py -j 3`).
  - `selfhost/parse/qa_parse_native.ax`: `TOTAL 2 PASS 2 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`).
- **Static & Harness Checks**:
  - `python tools/archcheck.py`: `256 files scanned, 0 violations`
  - `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T551`: `0 REFUSED`
  - `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`

## Files changed

- compiler/diag/code.ax
- compiler/hir/hir.ax
- compiler/hir/lower.ax
- compiler/own/unsafe.ax
- compiler/resolve/resolver.ax
- compiler/syntax/ast.ax
- compiler/syntax/parse.ax
- compiler/types/check/items.ax
- compiler/types/typeck.ax
- tests/selfhost/parse/qa_parse_qa_edge.ax.in
- tests/ui/comptime/comptime_capability_sandbox_neg.ax
- tests/ui/comptime/comptime_fn_block_const_generics_ok.ax
- tests/ui/comptime/comptime_runtime_call_and_capture_neg.ax
- tests/ui/comptime/comptime_unsafe_sandbox_boundary_neg.ax
