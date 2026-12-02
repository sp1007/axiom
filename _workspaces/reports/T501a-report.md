# T501a report — unsafe fn-pointer coercion, fixed-address alignment/layout checks, `static_addr` in `@addr` fn

## Summary
- **F1** (SPEC-50 AXS-UNS-004 rule 3): a safe `fn(A) -> R` item or pointer now coerces to `unsafe fn(A) -> R` (let annotation,
  call argument, struct field, assignment, return / block tail). The converse is `AX_TYPE_MISMATCH` from typeck at the coerced
  expression; no `AX_VERIFY_*` is produced for either direction.
  - `compiler/types/types.ax`: `type_vars_unify_compound` no longer unifies `fn` with `unsafe fn` (unification used to ignore
    `is_unsafe`, so typeck accepted both directions and the verifier rejected both).
  - `compiler/types/typeck.ax`: `coerce` gets a `TY_FN -> TY_FN` branch (`tc_fn_sig_unify` checks ABI, params, result);
    `check_block` lets a safe-fn tail meet an expected `unsafe fn` (`tc_fn_unsafe_widen`).
  - `compiler/verify/verifier.ax`: `verify_value_flows_into(dest, src)` = `verify_types_compatible` plus the one-way safe ->
    unsafe fn rule (same ABI/params/result). It is used at assignment, aggregate fields, call result and call arguments, so the
    verifier still rejects unsafe -> safe if it ever reached MIR. No new MIR instruction: the coercion does not change the value.
- **F2** (SPEC-50 AXS-UNS-024 rule 3, SPEC-55 AXS-ADR-014): new codes in `compiler/diag/code.ax`:
  `AX_UNSAFE_MISALIGNED_AT` = 257 and `AX_UNSAFE_INVALID_AT_LAYOUT` = 258 (next free numbers after `AX_ADDR_BAD_TARGET` = 256).
  typeck `tc_check_addr_object` runs on item-scope `@addr` statics (in `tc_validate_addr_item`) and on block-scope `@addr`
  let/static (in `check_block`):
  - layout: a type has a defined layout when it is a scalar, pointer, fn pointer or array of such; has any `@repr(..)` other than
    `Axiom`; or is a struct/tuple with at most one non-zero-sized field, or an enum with no payload. A default struct/tuple with
    two or more non-ZST fields, an enum with a payload, an array of those, `Str` and slices get `AX_UNSAFE_INVALID_AT_LAYOUT`.
  - alignment: when `E` folds at compile time (item: the hidden const's `CONST_INT`; block: `eval_const_expr_int` on the hidden
    `let __ax_addr_<n>`), `E == 0 || E % align_of<T>() != 0` gives `AX_UNSAFE_MISALIGNED_AT` with integer `data.address` and
    `data.required_align`. Dynamic addresses are left to the oracle's `invalid_fixed_addr`. An ill-typed `E` (already
    `AX_TYPE_MISMATCH`) is not checked again.
  - Both are reported at the attribute span, like the other T501 placement diagnostics.
- **F4** (AXS-UNS-024 rule 1): `@addr(static_addr(S) + 0x200) fn g` used to fail with `AX_CONST_OVERFLOW`. The compile-time
  evaluator (the session's comptime oracle) has no static storage, so this cannot be a constant.
  - `compiler/hir/lower.ax`: when the hoisted `E` of an item-scope placement reads a place address (`static_addr`, `addr_of`,
    `address_of`, `address_of_mut`), the hidden `const __ax_addr_<n>: usize = E` becomes
    `unsafe fn __ax_addr_<n>() -> usize { E }` with the same symbol. This is `PlacementAddr.Dynamic`. `E` is still type-checked
    as `usize`, and the session no longer const-evaluates it.
  - `compiler/mir/builder.ax`: for such a placed fn, `fn_addr(g)`, `addr_of(g)` and `g as <int>` call the hidden function at run
    time. An item-scope overlay static with such an address also builds its fixed place from that call.
  - Result: the round trip `fn_addr(g) == addr_of(g) == (g as usize) == static_addr(S) + 0x200` holds in the oracle and natively.

## Decisions
- `fn_addr`-only expressions stay on the constant path. The oracle's comptime `fn_addr` is deterministic, and its reverse mapping
  (calling a pointer equal to the placed address) is already correct; T504a must not change that oracle path. Only place-address
  intrinsics trigger the runtime path. A non-intrinsic call stays rejected as before (`ui/unsafe/addr_attr_not_const.ax` unchanged).
- `@addr(0)` is always rejected for static/let (SPEC-50 AXS-UNS-024 rule 3). The SPEC-55 vector-table exception
  (freestanding `@at(0x0)`) belongs to E13.6 and is not implemented here.
- The alignment and layout checks apply to `static`/`let` objects only, as the rule says; `@addr` on `fn` is not checked.
- The verifier rule is direction-aware rather than symmetric, so it stays a check and is not just relaxed.
- F4 test: `modes: interp native` without `native-after`. It passes natively because the value uses are lowered in MIR. Calling a
  pointer equal to a dynamically placed fn's address natively still needs T504a's trampoline and is not covered.
- Limitation, recorded for T504a/T505: in the oracle, calling a pointer equal to a `static_addr`-based placed fn address is not
  mapped back to the fn, because `interp_find_placed_item` only knows constant placements and `interp.ax` is outside this task.

## Tests (new; each fails on HEAD — verified with the HEAD `axiomc2` of the snapshot: 7 FAIL, the 2 accepted-only ui files pass)
- `tests/ui/unsafe/fnptr_coercion/unsafe_to_safe_fnptr_rejected.ax`: 6 rejected sites (`AX_TYPE_MISMATCH`). HEAD gave `AX_VERIFY_*`.
- `tests/ui/unsafe/fnptr_coercion/safe_to_unsafe_fnptr_accepted.ax`: accepted, no diagnostics.
- `tests/ui/unsafe/fnptr_coercion/coerced_call_needs_unsafe.ax`: a coerced pointer still needs `unsafe` (`AX_UNSAFE_REQUIRED`).
- `tests/run/unsafe/fnptr_coercion/safe_to_unsafe_fnptr.ax`: interp + native, exact stdout `4 5 12 21 7 31`.
- `tests/run/unsafe/fnptr_coercion/addr_fn_static_addr_base.ax` (F4): interp + native, exact stdout `1 1 1 1 77`.
- `tests/ui/unsafe/addr_align_layout/addr_align_layout_negative.ax`: 13 expected diagnostics (misaligned, null, `[N]u32`
  misaligned, default struct, array of default struct, payload enum, tuple; block-scope let and static).
- `tests/ui/unsafe/addr_align_layout/addr_align_layout_positive.ax`: aligned scalars, `u8` at an odd address, `@repr(C)` struct
  and array of it, single-field struct, fieldless enum, bool, raw pointer, fn pointer, dynamic addresses.

## Results (snapshot `build-snap-T501a`, compiler `build/axiomc2.exe` from `python tools/build_axiomc.py --out build`; fixed point B==C OK, stage-0 guard OK)
- `axtest -j 2 --no-cache ui/unsafe run/unsafe mir/unsafe typeck`: `TOTAL 294 PASS 294 FAIL 0`, `WEAK-NATIVE 0`.
- `conformance/p13` (T505's on-disk suite in the main tree, run against the snapshot compiler): `TOTAL 38 PASS 36 FAIL 2`.
  The 2 failures are the pre-existing T504a item `req_owner_008_dynamic_addr_fn.ax [native, native-O1]` (`fn_addr` placement
  natively; it is 36/38 on HEAD as well, per the T505 report). T504a owns the fix.
- `python tools/taskgate.py --task T501a --changed @... --compiler build/axiomc2.exe -j 2`: `TASKGATE T501a exit=0`,
  `TOTAL 644 PASS 644 FAIL 0`, `Failing ids: none`, `BASELINE OK`, archcheck 0 violations, smoke OK, `WEAK-NATIVE 0` in the
  task's own tests. 37 selfhost ids were deferred to the periodic full run by taskgate's policy.
  - Note: the `--changed` file was built from this report's bullet lines and so held a few prose lines; taskgate listed them as
    unmatched and ignored them. All real changed files were in it.

## Files changed
- compiler/diag/code.ax
- compiler/hir/lower.ax
- compiler/mir/builder.ax
- compiler/types/typeck.ax
- compiler/types/types.ax
- compiler/verify/verifier.ax
- tests/run/unsafe/fnptr_coercion/addr_fn_static_addr_base.ax
- tests/run/unsafe/fnptr_coercion/safe_to_unsafe_fnptr.ax
- tests/ui/unsafe/addr_align_layout/addr_align_layout_negative.ax
- tests/ui/unsafe/addr_align_layout/addr_align_layout_positive.ax
- tests/ui/unsafe/fnptr_coercion/coerced_call_needs_unsafe.ax
- tests/ui/unsafe/fnptr_coercion/safe_to_unsafe_fnptr_accepted.ax
- tests/ui/unsafe/fnptr_coercion/unsafe_to_safe_fnptr_rejected.ax
- _workspaces/reports/T501a-report.md

STATUS: COMPLETE round=0
