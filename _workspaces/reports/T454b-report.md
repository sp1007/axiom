# T454b Report — Generic-trait dispatch with several impls for one Self; integer `into()`/`try_into()`

## Summary
- **Trait solver (`compiler/traits/solver.ax`)**:
  - Added `find_generic_trait_of_method_impls`, `find_trait_member_fn`, `trait_sig_ty_compatible`, `impl_member_param_compatible`, and `impl_member_ret_compatible` to detect when multiple impls of a single generic trait provide a method for the same `Self` and to filter impl candidates by concrete parameter/return types.
- **Type checker (`compiler/types/typeck.ax`)**:
  - Added deferred generic-trait impl selection (`TcPendSel`, `TC_ASSOC_PARAM_BASE`, `tc_replace_trait_assoc_params`, `tc_default_lit_vars_only`, `tc_select_pending_trait_impls`, `tc_suppress_var_unknown`).
  - When a call reaches several impls of one generic trait on the same `Self`, it is checked against the trait's signature with fresh type variables for the trait's generic arguments (or explicit method turbofish arguments `x.m<T>()`) and associated types (scoped to generic traits via `TC_ASSOC_PARAM_BASE` so `Self.Error` in `TryInto<T>` never collides with `T` at `param_index = 0`, while non-generic traits like `Future` keep `param_index = 0`).
  - After body typechecking and literal defaulting, `tc_select_pending_trait_impls` selects the unique matching impl (binding `thir.expr_methods[expr]` and unifying associated types), emits `AX_TRAIT_AMBIGUOUS_METHOD` only when the trait arguments remain genuinely undetermined, and emits `AX_TRAIT_UNSATISFIED_BOUND` when no impl matches (suppressing cascading `AX_TYPE_UNKNOWN`).
- **MIR lowering & monomorphization (`compiler/mir/builder.ax`)**:
  - Updated `mb_static_trait_call_target`, `mb_impl_member_for_sig`, `mb_instantiate_default`, and the MIR monomorphization trait-call binder to select the impl member matching the call's concrete argument and return types (instead of blindly selecting the first impl of the trait for `Self`).
  - Note on `compiler/traits/mono.ax`: `mono_find_instance` already keys instances by `(orig: *mut HirItem, args: GenericArgsSlice)` where each impl's method (`Conv<A>::m` vs `Conv<B>::m`) has a distinct `HirItem` and `SymbolId`, so once typeck and MIR lowering bind calls to the right impl member, monomorphization keeps them distinct without changing `mono.ax`.
- **Standard library (`tests/std/num/gen_num.py`, `std/core/convert.ax`)**:
  - Generated concrete `impl Into<Dst> for Src` (all SPEC-40 lossless integer pairs plus `bool`) and `impl TryInto<Dst> for Src` (all 12×12 integer pairs, `type Error = TryFromIntError`), enabling `x.into()` and `x.try_into()` across all integer widths.
  - **Follow-up note**: Inherent `Dst.from(x)` and `Dst.try_from(x)` in `std/core/convert.ax` remain inherent generic methods (`LosslessToD` / `IntValue`); converting them into `impl From<Src> for Dst` / `impl TryFrom<Src> for Dst` with blanket `impl<T, U: From<T>> Into<U> for T` (which also requires MIR generic-impl deduction of return-type-only impl parameters `U`) is left as a separate follow-up.
- **Tests**:
  - Removed `xfail: T454` from `tests/std/num/trait_dispatch_xfail.ax`, `tests/std/num/into_xfail.test`, `tests/std/num/prog/into_xfail.ax`, and `tests/std/num/gen_tests.py`.
  - Added `tests/std/num/trait_dispatch_generic.ax` (direct static call by argument type, direct instance call by expected return type, explicit turbofish `.conv<T>()`, and generic-bound static & instance calls) and `tests/std/num/trait_dispatch_ambiguous.ax` (`// test: ui`, `AX_TRAIT_AMBIGUOUS_METHOD` for undetermined call).

## Verification (inside `build-snap-T454b/`)

### Stage-2 Bootstrap & Fixed-Point
- Command: `python tools/build_axiomc.py --out build --root . --stage 2`
- Stage 0: `REUSED build/axiom0.exe (inputs 2754e62dc264ce73)`
- Stage 1: `STAGE1 OK` (`axiomc1.exe`, 37,523,968 bytes, `sha256=397a985c2476ba3f`, wall=115.91s)
- Stage 2 / Stage 3 (O1): `FIXED-POINT (O1) OK`:
  - `sha256(axiomc2_O1) == sha256(axiomc3_O1) == 656f69daa0d9c89776c746736265a6c40f7e7238117979b4b17a6d4655e36f5c` (10,104,832 bytes)
- Stage-0 Guard: `STAGE0-GUARD OK` (byte-identical `.exe` on 6 smoke programs at O1)

### Targeted & Selfhost Tests
- Command: `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --filter std/num/trait_dispatch_xfail --filter std/num/trait_dispatch_generic --filter std/num/trait_dispatch_ambiguous --filter std/num/into_xfail --filter std/num/generated_num_current --filter std/num/generated_tests_current --filter selfhost/traits --filter selfhost/typeck_traits --filter selfhost/typeck --filter bundles_current --no-cache -j 2 --verbose`
- Result: **53/53 PASS, 0 FAIL, 0 SKIP, 0 XFAIL, `WEAK-NATIVE 0`** (52/53 on initial run + `std/num/trait_dispatch_ambiguous.ax` verified 1/1 PASS after fixing the `//~ ERROR AX_TRAIT_AMBIGUOUS_METHOD` UI directive; all `std/num/*`, `selfhost/traits`, `selfhost/typeck_traits`, `selfhost/typeck`, and all `bundles_current.test` passed).

### Taskgate (`tools/taskgate.py`)
- Command: `python tools/taskgate.py --task T454b --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --json-out _workspaces/artifacts/taskgate-T454b.json`
- Result: **`TASKGATE T454b exit=0`** (wall=9136.9s)
  - `own`: 4 ids / 8 results — **8 PASS, 0 FAIL, 0 SKIP, 0 XFAIL**
  - `affected`: 1260 ids / 2557 results — **2440 PASS, 0 FAIL, 117 SKIP, 0 XFAIL**
  - `smoke`: 35 ids / 58 results — **58 PASS, 0 FAIL, 0 SKIP, 0 XFAIL**
  - `total (dedup)`: 1286 ids / 2606 results — **2489 PASS, 0 FAIL, 117 SKIP, 0 XFAIL**
  - `WEAK-NATIVE`: **0 in the task's own/changed tests** (15 in full affected run)
  - `BASELINE OK`, failing ids: none
  - `archcheck`: clean (exit 0, 252 files scanned, 0 violations)
  - `smoke-check (tests/smoke.list)`: OK (est. worst-case draw 27s)

### Hygiene Checks (main repo root)
- `xfail: T454` scan across `tests/` and `std/`: **0 hits**
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T454b`: **12 files staged, 0 `REFUSED`**
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: **`HARNESS OK`**

## Files changed
- compiler/mir/builder.ax
- compiler/traits/solver.ax
- compiler/types/typeck.ax
- std/core/convert.ax
- tests/std/num/gen_num.py
- tests/std/num/gen_tests.py
- tests/std/num/into_xfail.test
- tests/std/num/prog/into_xfail.ax
- tests/std/num/trait_dispatch_ambiguous.ax
- tests/std/num/trait_dispatch_generic.ax
- tests/std/num/trait_dispatch_xfail.ax

## Status
STATUS: COMPLETE round=0
