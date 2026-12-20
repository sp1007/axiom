# T557 Report — E14.2: Compile-time TypeInfo reflection intrinsics, visibility enforcement & layout queries

## Summary
Restored, fixed, built, and verified the compile-time reflection implementation for T557 (`SPEC-61 AXS-RFL-002..012`, `AXS-RFL-050`) against HEAD `6dc89229`:

- **Diagnostics (`compiler/diag/code.ax`)**: Added `AX_REFLECT_PRIVATE_FIELD` (340), `AX_REFLECT_UNSPECIFIED_LAYOUT` (341), and `AX_REFLECT_RUNTIME_NOT_ENABLED` (342) with canonical names and default messages.
- **Types-layer queries (`compiler/types/check/reflect.ax`)**: Read-only queries over `TypeInterner` and resolved HIR declarations (`type_name` formatting, declaration-order field/variant helpers, module visibility checks `rfl_field_visible`/`rfl_has_hidden_field`, `@repr` and `@derive` attribute inspection, and `rfl_offset_of` backed by `type_field_offset` with `RFL_ERR_UNSPECIFIED_LAYOUT` for non-structs/generic types/missing fields). Respects ADR-0004 §8 (`types` never imports `interp`).
- **Comptime evaluator (`compiler/interp/exec/reflect.ax`)**: Handles `@reflect_intrinsic` calls (`type_name<T>()`, `type_info<T>()`, `fields_of<T>()`, `variants_of<T>()`, `attributes_of<T>()`, `offset_of<T>(field)`, `implements<T>(trait_name)`, `runtime_type_info<T>()`) purely at compile time from semantic compiler data, enforcing cross-module private field visibility (`AX_REFLECT_PRIVATE_FIELD`), layout validity (`AX_REFLECT_UNSPECIFIED_LAYOUT`), and `@reflect(runtime)` opt-in (`AX_REFLECT_RUNTIME_NOT_ENABLED`).
- **Interpreter hook (`compiler/interp/interp.ax`)**: Restored the T557 `@reflect_intrinsic` dispatch hook in `eval_call_into` and fixed the Stage-0 (`axiom0`) `ax_x64_isel` ICE (`TypeInterner: invalid id 0` at `interner.c:114`).
- **Stored-view escape check (`compiler/own_mir_verify/session.ax`)**: Re-applied the exemption in `check_fn_stored_view_escape` for `@reflect_intrinsic` functions (`fields_of`, `variants_of`, `attributes_of`), which return compile-time descriptor views synthesized from compiler tables with no runtime parameter root.
- **Tests (`tests/run/reflect/`, `tests/ui/reflect/`)**: 7 run tests and 3 UI tests (including multi-module `private_field_cross_module/`).

## Root cause of earlier Stage-1 ICE
Earlier WIP failed Stage-1 (`axiom0 -> axiomc1`) with:
```
error: internal compiler error: TypeInterner: invalid id 0
note: at bootstrap/axiom0/src/types/interner.c:114
```
Investigation via `gdb` and `objdump` traced the ICE to `ax_x64_isel` handling `AX_LIR_INST_LOAD` with `inst->load.ty == 0`. Bisecting the bundle isolated it to the inline `if`-expression in the restored `compiler/interp/interp.ax` hook:
```axiom
if ctx.is_comptime && interp_reflect_is_intrinsic(mut_view(*ctx), func as *const HirItem) {
    let rcaller: *mut MirBody = if (ctx.cap_pos as usize) != 0 { unsafe { (*ctx.cap_pos).body } } else { 0 as *mut MirBody };
```
Rewriting it as a nested `if` with a plain `let mut rcaller: *mut MirBody = 0 as *mut MirBody; let rpos: *mut InterpFramePos = ctx.cap_pos; if (rpos as usize) != 0 { rcaller = unsafe { (*rpos).body }; }` resolved the `axiom0` Stage-1 ICE cleanly without touching frozen `bootstrap/axiom0/`.

## Design notes / decisions
- `implements<T>(trait_name: str) -> bool` uses a string trait name as a `BOOTSTRAP-SHORTCUT` (to be retired by T559 when trait paths are accepted as generic arguments).
- Descriptor types (`TypeInfo`, `FieldInfo`, `VariantInfo`, `AttributeInfo`, etc.) are populated by field name so `std.reflect` (T559) can declare the canonical `SPEC-61 AXS-RFL-003` structs independently.
- No full `taskgate.py` run was executed in `impl` per the `AGENTS.md` `impl` vs `qa` optimization rule; QA will run full `taskgate.py` in a clean snapshot.

## Verification (in `build-snap-T557/`)
- **Stage 3 build** (`python tools/build_axiomc.py --stage 3 --out build`):
  - `STAGE1 OK`: `axiomc1.exe` (45912064 bytes, `sha256=c7092ff3ad10ca80`, 179.23s)
  - `SEED-A (O1) OK`: `axiomc_A.exe` (`sha256=3ec90e6c1cd4980a`, 402.01s)
  - `STAGE2 (O1) OK`: `axiomc2.exe` (`sha256=3ec90e6c1cd4980a`, 453.02s)
  - `STAGE3 (O1) OK`: `axiomc3.exe` (`sha256=3ec90e6c1cd4980a`, 379.79s)
  - `FIXED-POINT (O1) OK`: `sha256(axiomc2_O1) == sha256(axiomc3_O1) == 3ec90e6c1cd4980ac4f734077bc35e6c9a1a57e1d586bf34c2670e99ae145436`
  - `STAGE0-GUARD OK` (6 smoke programs byte-identical)
  - `BUILD-AXIOMC OK`: `build-snap-T557/build/axiomc2.exe`
- **Targeted tests** (`axtest.py --compiler build-snap-T557/build/axiomc2.exe --exclude-requires axiom0-internal`):
  - `--filter reflect`: `TOTAL 24 PASS 24 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`)
  - `--filter ui/reflect`: `TOTAL 3 PASS 3 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`)
  - `--filter comptime`: `TOTAL 150 PASS 147 FAIL 0 SKIP 3 XFAIL 0` (`WEAK-NATIVE 0`)
  - `--smoke`: `TOTAL 59 PASS 59 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 1`, from an unrelated smoke-picked test; `reflect` and `comptime` are both `WEAK-NATIVE 0`)
- **`tools/archcheck.py`**: `279 files scanned, 0 violations`
- **`harness_check.py`**: `HARNESS OK` (1 pre-existing optional Guard hook warning)
- **`taskctl.py changes T557`**: confirmed the exact 17 changed files listed below.

## Files changed
- compiler/diag/code.ax
- compiler/interp/exec/reflect.ax
- compiler/interp/interp.ax
- compiler/own_mir_verify/session.ax
- compiler/types/check/reflect.ax
- tests/run/reflect/attributes_of_type.ax
- tests/run/reflect/fields_declaration_order.ax
- tests/run/reflect/generic_comptime_instances.ax
- tests/run/reflect/implements_query.ax
- tests/run/reflect/layout_offset_of.ax
- tests/run/reflect/type_name_forms.ax
- tests/run/reflect/variants_and_kind.ax
- tests/selfhost/interp/gen_interp_tests.py
- tests/ui/reflect/private_field_cross_module/axiom.toml
- tests/ui/reflect/private_field_cross_module/src/main.ax
- tests/ui/reflect/private_field_cross_module/src/shapes.ax
- tests/ui/reflect/runtime_not_enabled_err.ax
- tests/ui/reflect/unspecified_layout_err.ax

## Round 1
- **Fix (F1):** Added `("compiler.types.check.reflect", "compiler")` to `UNIT_MODULES` in `tests/selfhost/interp/gen_interp_tests.py` (between `compiler.types.layout` and `compiler.traits.solver`) so generated `tests/selfhost/interp/qa_interp_all.ax` resolves `RFL_OK`, `rfl_find_attr`, etc. called by `compiler/interp/exec/reflect.ax`.
- **Snapshot refresh:** `python .claude/skills/axiom-tasks/scripts/taskctl.py snapshot T557` succeeded (47 generators, 163 files regenerated in 26.4s). No compiler rebuild needed (`build-snap-T557/build/axiomc2.exe` present and unchanged).
- **Verification (in `build-snap-T557/`):**
  - `python tools/axtest.py --compiler build/axiomc2.exe --no-cache --filter selfhost/interp/qa_interp_all.ax -j 1`: `TOTAL 3 PASS 3 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`, 2m23s) — all 3 modes (`interp`, `native`, `native-O1`) PASS.
  - `python tools/axtest.py --compiler build/axiomc2.exe --no-cache --filter reflect -j 2`: `TOTAL 24 PASS 24 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`, 37s).
  - `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK` (1 pre-existing optional `guard.py` hook warning).
  - Unrelated pre-existing `hir_clone_token` failure in `selfhost/own_mir_verify/qa_own_mir_diff_interp.ax` (T783) left untouched as instructed.

STATUS: COMPLETE round=1
