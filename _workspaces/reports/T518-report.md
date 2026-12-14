# T518 report

## Summary
Implemented E13.4 constant-time secret verification (`@constant_time`, `@secret`, `Secret<T>`, `AX_SEC_TIMING_LEAK`) and optimization-proof barrier/branchless lowering (`ct_select*`, `black_box`, `zeroize_memory`, `spectre_index`) across diagnostics, MIR, verifier, interpreter, LIR, and x86-64 codegen (`SPEC-53 AXS-SEC-020..024`, `REQ-OPT-353`).

## Implementation Details
1. **Diagnostics (`compiler/diag/code.ax`)**:
   - Registered `AX_SEC_TIMING_LEAK` (`215u32`, matching `compiler/diag/ux2/mod.ax:91`), `AX_SEC_SECRET_IMPLICIT_COPY` (`188u32`), `AX_SEC_SECRET_EXPOSURE` (`189u32`), `AX_SEC_INVALID_CONSTANT_TIME_ATTR` (`190u32`), and `AX_CAP_ZERO_COPY_DESERIALIZE_UNPROVEN` (`191u32`) in both `diag_code_name` and `diag_code_default_message`.
2. **MIR Representation & Barrier Lowering (`compiler/mir/mir.ax`, `compiler/mir/mod.ax`, `compiler/mir/builder.ax`, `compiler/mir/async_lower.ax`)**:
   - Added `is_secret` on `MirLocalDecl` and `is_constant_time`, `ct_invalid_attr`, `ct_str_in`, `ct_hir` on `MirBody` (propagated in `mir_build_fn_subst`, `mir_build_closure`, `HIR_STMT_LET`, and `clone_mir_body`).
   - Added `MIR_VOLATILE_TAG_BLACK_BOX`, `MIR_VOLATILE_TAG_ZEROIZE`, and `MIR_ATOMIC_TAG_CT_SELECT` tags on `MIR_STMT_ATOMIC` so `optir`, `const_fold`, `dce`, and `inline` preserve all operands and never eliminate or reorder barriers under `-O1`.
   - Intercepted `black_box`, `zeroize_memory` (`MIR_VOLATILE_SET(ptr, 0u8, len)` + `MIR_ATOMIC_COMPILER_FENCE(SEQ_CST)`), `ct_select*`, and `spectre_index` (`idx < len` -> branchless `ct_select` + `MIR_HW_FENCE_LFENCE`) in `mb_try_build_ct_barrier_call`.
3. **MIR Constant-Time Verifier (`compiler/verify/verifier.ax`)**:
   - Implemented `mir_verify_constant_time` and wired it into `verify_mir`.
   - Seeds secret taint from `@secret` parameters/locals and `Secret<T>` / `@secret` structs (walking through `view<T>`, `mut_view<T>`, pointers, arrays, slices, tuples, and nested struct fields), propagates taint monotonically to fixpoint across MIR statements/calls (clearing taint only on explicit `declassify`), and rejects secret-dependent `SwitchInt` branches, secret-dependent `Index`/`SubSlice` memory indexing & pointer offsets, variable-latency `DIV`/`REM`/float operations, and calls to non-`@constant_time` functions on secret arguments with `AX_SEC_TIMING_LEAK` (and `@constant_time async fn` with `AX_SEC_INVALID_CONSTANT_TIME_ATTR`).
4. **Interpreter Oracle (`compiler/interp/interp.ax`)**:
   - Added `MIR_VOLATILE_TAG_BLACK_BOX` and `MIR_ATOMIC_TAG_CT_SELECT` dispatch in `interp.ax` for full `interp`/`native`/`native-O1` differential parity.
5. **LIR & x86-64 Codegen (`compiler/lir/lir.ax`, `compiler/lir/mod.ax`, `compiler/lir/builder.ax`, `compiler/target/x64/frame.ax`, `compiler/target/x64/isel.ax`)**:
   - Added `LIR_INST_CT_SELECT` (`145u8`) and `LIR_INST_BLACK_BOX` (`146u8`) with LIR formatting (`ct_select v...`, `black_box v...`), `lir_verify_constant_time`, frame liveness accounting, and both `-O0` and `-O1` x86-64 lowering (`TEST` + `CMOVNE` `48 0f 45 c1` + `X64_MI_COMPILER_BARRIER`, and `LFENCE` `0f ae e8` for `spectre_index`).
   - Verified `-O1` native output of `tests/ui/constant_time/constant_time_ok_run.ax` via `objdump -d` emits `48 0f 45 c1 cmovne %rcx,%rax` and `0f ae e8 lfence` and prints `456`.

## Round 1 Fixes (QA Findings)
1. **Secret pointer offset (`p + secret_off` / `p - secret_off`) (`compiler/verify/verifier.ax`)**:
   - Detected `MIR_TERM_CALL` with `func.kind == MIR_OP_CONST && func.constant.kind == MIR_CONST_INT` where `ct_safe_type_get(func.constant.ty).kind` is `TY_BUILTIN_PTR_ADD` or `TY_BUILTIN_PTR_SUB`, emitting `AX_SEC_TIMING_LEAK` when `args[1]` (the offset operand) is secret-tainted.
2. **Duplicate `AX_SEC_INVALID_CONSTANT_TIME_ATTR` on `@constant_time async fn` (`compiler/verify/verifier.ax`, `compiler/mir/async_lower.ax`)**:
   - Skipped `mir_verify_constant_time` when `body.async_lowered` is true, cleared `ct_invalid_attr` on cloned async bodies in `clone_mir_body`, and deduplicated `ct_emit_diag` against existing `(code, file, start, end)` entries in `DiagSink` so repeated `verify_mir` passes never emit duplicate diagnostics.

## Files changed
- compiler/diag/code.ax
- compiler/interp/interp.ax
- compiler/lir/builder.ax
- compiler/lir/lir.ax
- compiler/lir/mod.ax
- compiler/mir/async_lower.ax
- compiler/mir/builder.ax
- compiler/mir/mir.ax
- compiler/mir/mod.ax
- compiler/target/x64/frame.ax
- compiler/target/x64/isel.ax
- compiler/verify/verifier.ax
- tests/lir/constant_time/ct_barriers_lir.ax
- tests/lir/constant_time/ct_barriers_lir.test
- tests/lir/constant_time/ct_barriers_o1_lir.test
- tests/ui/constant_time/constant_time_ok_run.ax
- tests/ui/constant_time/constant_time_ok_run.stdout
- tests/ui/constant_time/secret_branch_neg.ax
- tests/ui/constant_time/secret_div_rem_neg.ax
- tests/ui/constant_time/secret_index_neg.ax
- tests/ui/constant_time/secret_struct_taint_neg.ax

## Tests
All builds and tests ran inside `build-snap-T518/` (`HEAD 20e9acb`):
- `python tools/build_axiomc.py --out build-snap-T518/build --root build-snap-T518 --stage 3`: `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == bf5d0e791af8bd1d57ca2b70eec37a7627b5e2b8844cf22d01962d1fd03148f9` (`11532288` bytes), `STAGE0-GUARD OK`.
- `axtest.py --no-cache --filter constant_time` (incl. QA `ct_adversarial_neg.ax` and `ct_declassify_ok_run.ax`): `TOTAL 13 PASS 13 FAIL 0`, `WEAK-NATIVE 0`.
- `axtest.py --filter diag_code_names`: `TOTAL 2 PASS 2 FAIL 0`, `WEAK-NATIVE 0`.
- `axtest.py --filter selfhost/verify`: `TOTAL 7 PASS 7 FAIL 0`, `WEAK-NATIVE 0`.
- `axtest.py --smoke`: `TOTAL 59 PASS 59 FAIL 0`, `WEAK-NATIVE 0`.
- `python tools/archcheck.py`: `272 files scanned, 0 violations`.
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T518`: exit 0, 0 `REFUSED`.
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`.

## Spec deviations
none

STATUS: COMPLETE round=1
