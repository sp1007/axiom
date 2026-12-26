# T534a Report — E13.1 Unsupported `unsafe asm` is an error; `@naked` emits only author's code

## Summary
Implemented strict inline-assembly validation using the encoder itself (single source of truth, no second mnemonic list) and tightened `@naked` code emission so only `X64_MI_INLINE_ASM` instructions are emitted.

## Changes
- `compiler/target/x64/encode.ax`:
  - Added `X64_ASM_OK` / `X64_ASM_ERR_UNKNOWN_MN` / `X64_ASM_ERR_BAD_OPERAND` / `X64_ASM_ERR_OPERAND_COUNT` / `X64_ASM_ERR_BYTE_RANGE` / `X64_ASM_ERR_BAD_NUM`, `X64AsmErr`, `x64_asm_err_none`, `x64_asm_set_err`, and mnemonic arity helpers (`x64_asm_is_zero_op_mn`, `x64_asm_is_one_op_mn`, `x64_asm_is_two_op_mn`).
  - Changed `x64_encode_inline_asm_line` to return `bool` and populate `X64AsmErr` on unknown mnemonics, invalid operands, wrong operand counts, bad `.byte` numbers, and out-of-range `.byte` values (`0..255`).
  - Added `x64_encode_inline_asm_checked` and made `x64_encode_inline_asm` delegate to it.
  - Rewrote inline `if/else` value expressions as `let mut ...; if ... { ... }` so frozen Stage-0 `axiom0` lowers them without hitting `TypeInterner: invalid id 0`.
- `compiler/target/x64/mod.ax`: re-exported the new inline-asm error constants/struct and `x64_encode_inline_asm_checked`.
- `compiler/target/x64/frame.ax`: updated `x64_encode_mi_inst` and `x64_encode_mi_inst_obj` so `X64_FRAME_KIND_NAKED` emits only `X64_MI_INLINE_ASM` instructions (skipping parameter spills, saves, frame ops, and returns).
- `compiler/driver/pipeline.ax`:
  - Added `pipe_check_inline_asm_hir` (called from `pipeline_stage_own`) to walk all HIR items (including uncalled functions and uninstantiated generics) and validate every `unsafe asm(...)` template via a scratch `ObjModel` section using `x64_encode_inline_asm_checked`.
  - Reports `AX_TARGET_UNSUPPORTED_OP` at the asm expression span quoting the offending token/line and suggesting `.byte` encodings (e.g. `.byte 0xF4` for `hlt`, `.byte 0xFA` for `cli`).
  - Updated `driver_emit_build_mi_body_obj` to short-circuit `X64_FRAME_KIND_NAKED` functions so only `X64_MI_INLINE_ASM` instructions are encoded.
  - Added explicit pointer type annotations (`HirAsmOperand`, `HirExpr`, `HirFieldInit`, `HirMatchArm`, `HirStmt`, `HirItem`, `Section`), hoisted `unsafe` field reads out of conditions, and replaced `str` return / inline `if/else` expressions for Stage-0 compatibility.
- Added tests:
  - `tests/ui/inline_asm/unsupported_mnemonics.ax`
  - `tests/ui/inline_asm/bad_operands.ax`
  - `tests/run/inline_asm/naked_params.ax`

## Verification
All builds and tests ran inside `build-snap-T534a/`:
- `python tools/build_axiomc.py --stage 3 --out build`:
  - `STAGE1 OK: 34307584 bytes, sha256=31443a543d32f834, wall=255.16s`
  - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 9ca7d459543e83535ff8fe215eb127ec7d060e00ee020daf21573a4205dda586 (11197952 bytes)`
  - `STAGE0-GUARD OK: axiomc1 and B produced byte-identical .exe on 7 smoke program(s)`
  - `BUILD-AXIOMC OK`
- `python tools/axtest.py --compiler build/axiomc.exe ui/inline_asm run/inline_asm encode run/tls_clobber`:
  - Initial run: `TOTAL 57 PASS 56 FAIL 1 SKIP 0 XFAIL 0 WEAK-NATIVE 0` (only failure was stale generated `tests/encode/axiom/gnu_as_vectors.ax` in the snapshot).
  - After running `python tools/gen_encode_tests.py` inside `build-snap-T534a/`: `encode/encode_tables_current.test` -> `TOTAL 1 PASS 1 FAIL 0 WEAK-NATIVE 0`.
  - Combined targeted result: **57/57 PASS, `WEAK-NATIVE 0`**.
- `python tools/axtest.py --compiler build/axiomc.exe --smoke`:
  - `TOTAL 60 PASS 60 FAIL 0 SKIP 0 XFAIL 0 WEAK-NATIVE 0`.
- Repro verification:
  - `_workspaces/parked/arch-findings-1225/asm1.ax`: `check` exits 1 with `AX_TARGET_UNSUPPORTED_OP` on `cli` (suggesting `.byte 0xFA`) and `frobnicate rax, 7` (suggesting `.byte ...`).
  - `_workspaces/parked/arch-findings-1225/naked_param.ax` (`-O0`): prints `77` (previously `1441488`).
  - `tests/run/inline_asm/naked_params.ax` (`-O0`, `-O1`, `-O2`): prints `p0=77 p1=77 p2=77 p3=77 p4=77 p5=77 p6=77` at all three opt levels; `objdump -d` shows each `@naked` function `n0..n6` contains only `c3` (`ret`).
- `python tools/archcheck.py`: `292 files scanned, 0 violations`.
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T534a`: exit 0.

## Notes / Open questions
- Register save set shrinking around inline asm (last bullet of Scope) was left untouched per the task's guidance ("If this grows, leave the saving as it is and report a follow-up").
- Existing `compiler/types/check/profiles.ax:fre_type_ok_in_naked_sig` (outside T534a's `paths`) rejects float parameters (`f32`/`f64`) in `@naked` signatures with `AX_TYPE_INVALID_NAKED_FN`; `tests/run/inline_asm/naked_params.ax` therefore covers 0..6 pointer and integer parameters. Follow-up: widen `fre_type_ok_in_naked_sig` if float parameters should be allowed in `@naked` functions.
- Note for QA: `tests/encode/axiom/gnu_as_vectors.ax` is a generated file (git-ignored/regenerated by `tools/gen_encode_tests.py` inside the snapshot); it was not modified in the main tree.

## Round 1 (QA Fix)
Fixed QA Round 0 findings F1 and F2:
- **F1 (`compiler/driver/pipeline.ax:pipe_check_asm_item`):** Stopped recursing into `HIR_ITEM_IMPL.members` (walk `HIR_ITEM_TRAIT` only), since `hir_postprocess_items` already shallow-clones every `impl` member onto `ctx.hir.items`. This eliminates duplicate `AX_TARGET_UNSUPPORTED_OP` diagnostics on `impl` methods (`tests/ui/inline_asm/qa_edge_cases.ax` now passes).
- **F2 (`tests/encode/axiom/gnu_as_vectors.ax`):** Regenerated git-tracked `tests/encode/axiom/gnu_as_vectors.ax` in the main tree using `python tools/gen_encode_tests.py` (`CRLF: 0 LF: 36080`; 10211 vectors across 76 instruction emitters) and added it to `## Files changed`.

### Round 1 Verification (`build-snap-T534a/`)
- `python .claude/skills/axiom-tasks/scripts/taskctl.py snapshot T534a`: refreshed (`HEAD 536c234 + 11 changed, 0 deleted file(s) of T534a`).
- `python tools/build_axiomc.py --stage 3 --out build`:
  - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 5ac27a0e1f124f34df19247c735bbd26b9751a670c4f234d3857e44a48e5b6b9 (11197952 bytes)`
  - `STAGE0-GUARD OK: axiomc1 and B produced byte-identical .exe on 7 smoke program(s)`
  - `BUILD-AXIOMC OK`
- `python tools/axtest.py --compiler build/axiomc2.exe ui/inline_asm run/inline_asm encode -j 2`:
  - `TOTAL 34 PASS 34 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0` (exit 0; includes `ui/inline_asm/qa_edge_cases.ax` and `encode/encode_tables_current.test`).
- `python tools/axtest.py --compiler build/axiomc2.exe --smoke -j 2`:
  - `TOTAL 59 PASS 59 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0` (exit 0).
- `python tools/archcheck.py`: `292 files scanned, 0 violations` (exit 0).
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK` (exit 0).

## Files changed
- compiler/driver/pipeline.ax
- compiler/target/x64/encode.ax
- compiler/target/x64/frame.ax
- compiler/target/x64/mod.ax
- tests/encode/axiom/gnu_as_vectors.ax
- tests/run/inline_asm/naked_params.ax
- tests/ui/inline_asm/bad_operands.ax
- tests/ui/inline_asm/unsupported_mnemonics.ax

STATUS: COMPLETE round=1
