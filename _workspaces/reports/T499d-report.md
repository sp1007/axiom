# T499d report — `@thread_local` float initializer expressions & fieldless-enum float constants

STATUS: COMPLETE round=0

## Summary
`@thread_local` static initializers containing float arithmetic, casts, references to float `const` items (including forward references), and aggregates containing them are now evaluated through the same IEEE-754 constant-evaluation session (`session_comptime_check_and_eval`) used for `const` and non-TLS `static` items, yielding bit-identical results across `--interp`, native `-O0`, and native `-O1`. Non-constant TLS initializers (function calls, nested non-const calls, `static mut` reads, non-terminating loops) are rejected with `AX_TYPE_INVALID_TLS_DECL`.

## Changes
1. **Typeck TLS deferral (`compiler/types/check/items.ax`, `check_thread_local_items`)**:
   - Already-folded `@thread_local` statics (integers, literals, `LocalKey` function-pointer aggregates) are unchanged; `CONST_ERROR` still emits `AX_TYPE_INVALID_TLS_DECL`.
   - When `thir.symbol_consts` has no entry yet (`existing == 0`), top-level non-`LocalKey` `HIR_EXPR_CALL` / `HIR_EXPR_METHOD_CALL` initializers still report `AX_TYPE_INVALID_TLS_DECL` immediately in typeck (preserving `tests/ui/concurrency/tls/invalid_tls_decl.ax` even when earlier typeck errors prevent the session phase from running). All other unevaluated initializers (float arithmetic, casts, const references, aggregates) are deferred to `session_comptime_check_and_eval`.
2. **Session constant evaluator (`compiler/interp_opt/session.ax`)**:
   - Imported `AX_TYPE_INVALID_TLS_DECL`.
   - `sess_is_eval_item`: includes unevaluated `@thread_local` statics (`(ik == HIR_ITEM_STATIC || ik == 255u8) && (*it).is_tls`, accounting for `pipeline_mask_allowed_statics`'s temporary `255u8` kind mask) whose `symbol_consts` entry is empty. Already-folded TLS items (including `LocalKey`) are skipped.
   - `sess_eval_const_item`: when evaluation fails (`!ok`) on an item with `(*it).is_tls`, reports `AX_TYPE_INVALID_TLS_DECL` at `(*cexpr).span`.
   - Forward references from `@thread_local` statics to float `const`s defined later in the file automatically participate in the `SessPendingConsts` deferral worklist.
3. **Specification (`spec/SPEC-41-floating-point.md`, §1 `AXS-FLT-003` item 4)**:
   - Replaced the temporary `@thread_local` float initializers bullet with the final rule matching `static` constant initializers (with `AX_TYPE_INVALID_TLS_DECL` for non-constant initializers).
4. **Tests**:
   - `tests/run/float_const_tls/tls_expr_and_agg.ax`: scalar and aggregate (`[2]f64`, struct, tuple) TLS with `0.5 * 2.0`, `-(1.0 / 3.0)`, `f32` `roundTiesToEven` rounding (`16777216.0f32 + 1.0f32`, `16777216.0f32 + 3.0f32`, `0.1f32 + 0.2f32`), `-0.0` from expression, forward and backward references to float `const`s, and run-time write-then-read; exact `to_bits` stdout verified against Python `struct.pack`.
   - `tests/run/float_const_tls/fieldless_enum_float_consts.ax`: fieldless enum `Mode` combined with `f32`/`f64` constants — `const` struct and `const` array with `Mode` + `f32` + `f64`, compile-time and run-time `match` on fieldless enum constants selecting float constants, and `@thread_local` struct initialized with fieldless enum + float expressions with run-time write-then-read.
   - `tests/ui/float_const_tls/non_const_call.ax`: direct non-const function call initializer -> `AX_TYPE_INVALID_TLS_DECL`.
   - `tests/ui/float_const_tls/non_const_expr.ax`: nested non-const call (`1.0 + make_f64()`), `static mut` read (`unsafe { SM }`), and non-terminating loop (`loop {}`) -> `AX_TYPE_INVALID_TLS_DECL`.

## Notes / Follow-up Observation
- While writing `fieldless_enum_float_consts.ax`, we observed a pre-existing x64 backend issue outside T499d's scope/locks: assigning a call result directly into a `@thread_local` field when an argument is loaded from the same TLS static (`TLS_CFG.bias = pick_const(TLS_CFG.mode)`) lowers the destination `@tls_addr` between loading the argument and `abi_arg 0`, clobbering the loaded argument in native codegen (`let next_bias = pick_const(TLS_CFG.mode); TLS_CFG.bias = next_bias;` works identically in interp and native). Recommended for a separate backend/isel follow-up task.

## Verification (isolated `HEAD + T499d` build in `build-T499d/`)
- `python tools/build_axiomc.py --stage 3 --root build-T499d/src --out build-T499d`:
  - `STAGE1 OK` (`axiomc1.exe`, sha256=`6b835717a76a30f2`)
  - `FIXED-POINT (O1) OK`: `sha256(axiomc2_O1) == sha256(axiomc3_O1) == 8cc30623059d958ce01ca8fc35b82dcdd40d1593c7f312d20a6f49193b3623d1` (10,407,424 bytes)
  - `BUILD-AXIOMC OK`
- `python tools/axtest.py --compiler build-T499d/axiomc2.exe --build-dir build-T499d run/float_const_tls ui/float_const_tls run/float_const ui/float_const ui/concurrency/tls run/concurrency/tls -j 2`:
  - `TOTAL 60 PASS 60 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`
- `python tools/axtest.py --compiler build-T499d/axiomc2.exe --build-dir build-T499d --smoke -j 2`:
  - `TOTAL 57 PASS 57 FAIL 0 SKIP 0 XFAIL 0`
- `python tools/archcheck.py`: `256 files scanned, 0 violations`
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T499d`: 0 `REFUSED`
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`

## Files changed
- compiler/types/check/items.ax
- compiler/interp_opt/session.ax
- spec/SPEC-41-floating-point.md
- tests/run/float_const_tls/tls_expr_and_agg.ax
- tests/run/float_const_tls/fieldless_enum_float_consts.ax
- tests/ui/float_const_tls/non_const_call.ax
- tests/ui/float_const_tls/non_const_expr.ax
