STATUS: COMPLETE round=1

# T534 Report — E13.1 Canonical `unsafe asm(...)` HIR/MIR/LIR Representation, Verification & x86-64 Codegen

## Summary
Implemented canonical typed inline assembly `unsafe asm("template", in("reg") val, out("reg") res, inout("reg") var, clobbers("flags", "memory"))` end-to-end across the Axiom self-hosted compiler pipeline (`SPEC-50`, `ADR-0039` Pillar 2, `SPEC-00 §9`), and resolved all 4 `round=0` QA findings in `round=1`:

1. **Syntax & HIR (`compiler/syntax/{ast.ax, parse.ax}`, `compiler/hir/{hir.ax, lower.ax}`)**:
   - Parsed canonical `unsafe asm("template", in("reg") expr, out("reg") place, inout("reg") place, clobbers("flags", "memory", ...))` without bang-macro (`asm!`), `::`, or `:=`.
   - Attached `AstAsmOperand`/`AstAsmClobber` and `HirAsmOperand`/`HirAsmClobber` payloads to `EXPR_UNSAFE` / `HIR_EXPR_UNSAFE` with synthetic `block` statements pointing to the exact lowered operand `HirExpr` nodes so existing `resolve`, `typeck`, and `own/unsafe` passes resolve symbols, infer operand types in `TypeMap`, and enforce unsafe boundaries seamlessly.
2. **MIR Representation & Lowering (`compiler/mir/{mir.ax, mod.ax, builder.ax, drop.ax, async_lower.ax}`)**:
   - Added `MIR_STMT_INLINE_ASM`, `MirAsmOperand`, `MirInlineAsm`, `mir_asm_parse_reg` (mapping x86-64 GPRs `rax`..`r15` / 32-/16-/8-bit aliases to `0..15` and `xmm0`..`xmm15` to `16..31`, rejecting `rsp`/`rbp`), MIR printing, and lowering from `HIR_EXPR_UNSAFE` (`is_inline_asm = true`) into `MIR_STMT_INLINE_ASM`.
   - Marked `MIR_STMT_INLINE_ASM` as a synchronization/acquire/release barrier in `mir_stmt_is_sync_barrier` / `mir_stmt_is_acquire_barrier` / `mir_stmt_is_release_barrier` and updated `mir_copy_stmt`, `drop.ax`, and `async_lower.ax` to preserve and rewrite `MIR_STMT_INLINE_ASM` operands and places.
3. **Verification (`compiler/verify/verifier.ax`, `compiler/diag/code.ax`)**:
   - Added diagnostic codes `AX_VERIFY_INLINE_ASM_IN_ORACLE` (`313`) and `AX_VERIFY_INLINE_ASM` (`314`) in `compiler/diag/code.ax`.
   - Verified clobber legality (`"memory"`, `"flags"`, `"cc"`, legal GPR/XMM registers), register constraint legality (rejecting unknown or reserved `rsp`/`rbp`), duplicate input/output constraints, output-vs-clobber conflicts, mutable place requirements (`verify_asm_place_mutable`: requiring `mut_flag` on root bindings without pointer/view indirection and `*mut T` / `mut_view<T>` when dereferencing pointers/views) for `out`/`inout`, definite initialization dataflow (`out`/`inout` mark locals initialized), and move/drop ownership transitions in `compiler/verify/verifier.ax`.
4. **MIR Interpreter Oracle Trap (`compiler/interp/interp.ax`)**:
   - Deterministically halts execution on `MIR_STMT_INLINE_ASM` by emitting `AX_VERIFY_INLINE_ASM_IN_ORACLE` and exiting with status `1` without crashing.
5. **Optimizer & LIR Lowering (`compiler/opt/{dce.ax, const_fold.ax, optir/mod.ax, inline/mod.ax, loop_xform/mod.ax, vectorize/mod.ax}`, `compiler/lir/{lir.ax, mod.ax, builder.ax}`)**:
   - Preserved `MIR_STMT_INLINE_ASM` across `-O1` passes (`dce`, `const_fold`, `optir` barrier + `addr_taken` operand retention).
   - Fixed `inline_remap_stmt` in `compiler/opt/inline/mod.ax` (`round=1`) to allocate a fresh `MirInlineAsm` and `MirAsmOperand` array in `arena` and remap `in_op` via `inline_remap_operand` and `out_place` via `inline_remap_place` (plus callgraph indirect-def and fn-addr-taken tracking).
   - Added `LIR_INST_INLINE_ASM`, `LirAsmOperand`, `LirInlineAsm`, and MIR->LIR lowering in `compiler/lir/builder.ax` with dedicated `out_tmp_vreg` scratch slots for conflict-free multi-register capture.
6. **x86-64 Machine Codegen, Peephole Barriers & Direct Binary Encoding (`compiler/target/x64/{encode.ax, frame.ax, isel.ax, mod.ax}`, `tests/encode/axiom/gnu_as_vectors.ax`)**:
   - Added `X64_MI_INLINE_ASM` (`69`) with full register def/use/flags-clobber/barrier modeling in `frame.ax` and `-O0`/`-O1` instruction selection in `isel.ax`.
   - Fixed EFLAGS and register/stack peephole modeling in `compiler/target/x64/frame.ax` (`round=1`): `x64_flags_are_dead_after` and `peep_cmp_zero_can_use_test` return `false` on `X64_MI_INLINE_ASM` (matching `FLAGS_DEF_USE`), `peep_inst_phys_def_mask` and `peep_inst_phys_use_mask` return `0xFFFFFFFFu32`, and `peep_opt_bb_stack` breaks on `X64_MI_INLINE_ASM`.
   - Implemented `x64_encode_inline_asm` in `compiler/target/x64/encode.ax` directly encoding x86-64 instructions (`cpuid`, `rdtsc`, `rdtscp`, `nop`, `pause`, `mfence`, `lfence`, `sfence`, `clc`, `stc`, `cqo`, `ud2`, `int3`, `ret`, GPR ALU/mov/shift/neg/not/inc/dec/bswap/imul/xchg/push/pop, SSE/XMM `movaps`..`movd`, `.byte`) and regenerated `tests/encode/axiom/gnu_as_vectors.ax` via `python tools/gen_encode_tests.py` (`round=1`).
7. **Tests (`tests/run/inline_asm/`)**:
   - `tests/run/inline_asm/x64_basic.ax`: verifies `CPUID`, `RDTSC`, `in`/`out`/`inout` GPR dataflow, `clobbers("flags", "memory")`, `rbx` preservation, and `XMM` dataflow natively at `-O0` and `-O1` (`stdout: cpuid=1 rdtsc=1 gpr=130 inout=55 xmm=10.5\n`, `WEAK-NATIVE 0`).
   - `tests/run/inline_asm/inline_opt.ax` (`round=1`): verifies multiple inlined call sites with `in`/`out`/`inout` local remapping, `*mut T` / `mut_view<T>` writes, and EFLAGS/stack-peephole barriers natively at `-O0` and `-O1` (`stdout: inl1=37 inl2=115 ptr=88 mv=64 cmp=1\n`, `WEAK-NATIVE 0`).
   - `tests/run/inline_asm/interp_trap.ax`: verifies `--interp` deterministically halts with `AX_VERIFY_INLINE_ASM_IN_ORACLE` (`exit 1`).
   - `tests/run/inline_asm/verify_illegal_reg.ax`: UI MIR verification test confirming illegal `out("rsp")` is rejected with `AX_VERIFY_INLINE_ASM`.
   - `tests/run/inline_asm/verify_immutable_out.ax` (`round=1`): UI MIR verification test confirming immutable `let` bindings, `*const T` derefs, and read-only `view<T>` derefs in `out`/`inout` are rejected with `AX_VERIFY_INLINE_ASM`.

## Verification
- **Stage-3 Fixed-Point Build (`build-T534`)**:
  `python -u tools/build_axiomc.py --out build-T534 --stage 3`
  - `STAGE1 OK: D:\projects\compiler\new lang\build-T534\axiomc1.exe (38982656 bytes, sha256=9d5c485ebb7afe63)`
  - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == c0f445036f1e4dc979a255477a5db967dfae5f1501be6b681fbc15ac44005671 (10521088 bytes)`
  - `STAGE0-GUARD OK: axiomc1 and B produced byte-identical .exe on 6 smoke program(s) (O1, incl. Xin chào thế giới)`
- **Targeted `axtest.py` & `-O1` Native Checks (`build-T534/axiomc2.exe`)**:
  - `run/inline_asm encode/encode_tables_current.test encode/axiom/gnu_as_vectors.ax`: `TOTAL 11 PASS 11 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`)
  - `--smoke --seed 0`: `TOTAL 58 PASS 58 FAIL 0 SKIP 0 XFAIL 0`
  - Explicit `-O1` native builds & runs of `tests/run/inline_asm/inline_opt.ax` and `tests/run/inline_asm/x64_basic.ax`: exact stdout match (`exit 0`)
- **Architecture & Harness Hygiene**:
  - `python tools/archcheck.py`: `archcheck: 256 files scanned, 0 violations`
  - `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T534`: `0 REFUSED`
  - `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`

## Files changed
- compiler/diag/code.ax
- compiler/hir/hir.ax
- compiler/hir/lower.ax
- compiler/interp/interp.ax
- compiler/lir/builder.ax
- compiler/lir/lir.ax
- compiler/lir/mod.ax
- compiler/mir/async_lower.ax
- compiler/mir/builder.ax
- compiler/mir/drop.ax
- compiler/mir/mir.ax
- compiler/mir/mod.ax
- compiler/opt/const_fold.ax
- compiler/opt/dce.ax
- compiler/opt/inline/mod.ax
- compiler/opt/loop_xform/mod.ax
- compiler/opt/optir/mod.ax
- compiler/opt/vectorize/mod.ax
- compiler/syntax/ast.ax
- compiler/syntax/parse.ax
- compiler/target/x64/encode.ax
- compiler/target/x64/frame.ax
- compiler/target/x64/isel.ax
- compiler/target/x64/mod.ax
- compiler/verify/verifier.ax
- tests/encode/axiom/gnu_as_vectors.ax
- tests/run/inline_asm/inline_opt.ax
- tests/run/inline_asm/interp_trap.ax
- tests/run/inline_asm/verify_illegal_reg.ax
- tests/run/inline_asm/verify_immutable_out.ax
- tests/run/inline_asm/x64_basic.ax
