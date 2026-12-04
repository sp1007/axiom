# T454b QA Report — Generic-trait dispatch with several impls for one Self; integer `into()`/`try_into()`

## Audit Summary
Reviewed `_workspaces/tasks/doing/T454b-fix-generic-trait-dispatch-several-impls-same-self.md`, `_workspaces/reports/T454b-report.md`, and the full diff across `compiler/traits/solver.ax`, `compiler/types/typeck.ax`, `compiler/mir/builder.ax`, `std/core/convert.ax`, `tests/std/num/gen_num.py`, `tests/std/num/gen_tests.py`, `tests/std/num/into_xfail.test`, `tests/std/num/prog/into_xfail.ax`, `tests/std/num/trait_dispatch_xfail.ax`, `tests/std/num/trait_dispatch_generic.ax`, and `tests/std/num/trait_dispatch_ambiguous.ax`.

- **Trait solver (`compiler/traits/solver.ax`)**:
  - `find_generic_trait_of_method_impls` correctly restricts deferred selection to the case where >=2 impls for `Self` provide the method and ALL of them belong to the same generic trait (inherent methods, distinct traits, or non-generic traits remain `TRAIT_AMBIGUOUS`).
  - `trait_sig_ty_compatible`, `impl_member_param_compatible`, and `impl_member_ret_compatible` perform non-unifying structural candidate filtering across primitives, pointers/views, slices/arrays, ADTs, tuples, and type/int variables.
- **Type checker (`compiler/types/typeck.ax`)**:
  - `TC_ASSOC_PARAM_BASE` (`0xFFFF0000u32`) scopes associated type `TY_PARAM` indices for generic traits so `Self.Error` in `TryInto<T>` does not collide with `T` (`param_index = 0`) while preserving `0u32` for non-generic traits (`Future`).
  - `check_expr_method_call` records `TcPendSel` with fresh type vars (or explicit method turbofish args) and associated-type vars, unifies expected return type when present, and defers impl selection until `tc_select_pending_trait_impls` (after body checking + literal-only defaulting, before `default_int_vars`).
  - Emits `AX_TRAIT_AMBIGUOUS_METHOD` only when >1 impl still matches, `AX_TRAIT_UNSATISFIED_BOUND` when 0 impls match, and suppresses cascading `AX_TYPE_UNKNOWN` on unresolved placeholders.
- **MIR lowering & monomorphization (`compiler/mir/builder.ax`)**:
  - `mb_static_trait_call_target`, `mb_instantiate_default`, and `mb_scan_or_rewrite_calls` all filter candidate impl members against the call's concrete argument and destination/return types via `mb_impl_member_sig_ok`, eliminating the silent first-impl miscompile.
- **Standard library & generators (`tests/std/num/gen_num.py`, `std/core/convert.ax`, `tests/std/num/gen_tests.py`)**:
  - Generates concrete `impl Into<Dst> for Src` (all SPEC-40 lossless integer pairs + `bool`) and `impl TryInto<Dst> for Src` (all 12x12 integer pairs, `type Error = TryFromIntError`). `gen_num.py --check` passes.
  - Follow-up for converting inherent `Dst.from`/`Dst.try_from` to `From`/`TryFrom` + blanket `Into`/`TryInto` is documented in the engineer report as allowed by task scope.
- **Artifact & snapshot parity**:
  - `build-snap-T454b/build/axiomc2.exe` SHA256: `656F69DAA0D9C89776C746736265A6C40F7E7238117979B4B17A6D4655E36F5C` (matches report `FIXED-POINT (O1) OK`).
  - All 11 T454b modified/added files are byte-identical (`SYNC_MISMATCHES=0`) between main repo and `build-snap-T454b/`.
  - No out-of-scope edits (`docs/`, `bootstrap/axiom0/`, `.claude/settings.json` untouched).

## Independent Verification (inside `build-snap-T454b/`)

1. **Generator check & targeted + selfhost suite**:
   - `python tests/std/num/gen_num.py --check` -> exit 0.
   - `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --filter std/num/trait_dispatch --filter std/num/into_xfail --filter std/num/generated_num_current --filter std/num/generated_tests_current --filter selfhost/traits --filter selfhost/typeck_traits --filter selfhost/typeck --filter bundles_current --no-cache -j 2 --verbose`
   - Result: **53/53 PASS, 0 FAIL, 0 SKIP, 0 XFAIL, `WEAK-NATIVE 0`**.
2. **Live mutation spot-proof (`tests/std/num/trait_dispatch_generic.ax`)**:
   - Mutated expected stdout (`5007` -> `5008`): **0/3 PASS, 3/3 FAIL** (`[interp]`, `[native]`, `[native-O1]`, `MUTATION_EXIT=1`).
   - Restored byte-identical (`HASH_RESTORED_MATCH=True`): **3/3 PASS** (`RESTORE_EXIT=0`, `WEAK-NATIVE 0`).
3. **Adversarial scratch probes (cleaned up after run)**:
   - Deferred inference (`let x = 5u32.conv(); let y: i32 = x;`), multi-param generic trait (`Pair<u8, i32>` vs `Pair<u8, i64>`), and nested generic forwarding (`outer<S: Conv<T>, T>` -> `inner`): **PASS** in both `--interp` and `-O1` (`ADV1_OK`).
   - Unmatched expected type (`let bad: u8 = 7u32.conv();`): rejected with `error[AX_TRAIT_UNSATISFIED_BOUND]` (1 error, 0 warnings; no cascading `AX_TYPE_UNKNOWN`).
   - Two distinct generic traits (`T1<i32>` and `T2<i64>`) with the same method name on `u32` even with expected type `i32`: rejected with `error[AX_TRAIT_AMBIGUOUS_METHOD]` (1 error, 0 warnings).
4. **Full `taskgate.py`**:
   - Command: `python -u tools/taskgate.py --task T454b --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --json-out _workspaces/artifacts/taskgate-T454b-qa.json`
   - Result: **`TASKGATE T454b exit=0`** (wall=12049.2s, axtest=11853.0s)
     - `own`: 4 ids / 8 results — **8 PASS, 0 FAIL, 0 SKIP, 0 XFAIL**
     - `affected`: 1260 ids / 2557 results — **2440 PASS, 0 FAIL, 117 SKIP, 0 XFAIL**
     - `smoke`: 35 ids / 58 results — **58 PASS, 0 FAIL, 0 SKIP, 0 XFAIL**
     - `total (dedup)`: 1286 ids / 2606 results — **2489 PASS, 0 FAIL, 117 SKIP, 0 XFAIL**
     - `WEAK-NATIVE`: **0 in the task's own/changed tests** (15 in full affected run)
     - `BASELINE OK`, failing ids: none
     - `archcheck`: clean (exit 0, 252 files scanned, 0 violations)
     - `smoke-check (tests/smoke.list)`: OK (est. worst-case draw 27s)

## Hygiene Checks (main repo root)
- `git grep -n "xfail: T454" -- tests std`: **0 hits** (empty)
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T454b`: **12 files staged, 0 `REFUSED`**
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: **`HARNESS OK`**

## Files changed
(none)

## Verdict
VERDICT: PASS round=0
