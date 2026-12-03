# T501d report — oracle maps a pointer to an `@addr(static_addr(S) + off) fn` back to the function

Round 0. Built and tested in `build-snap-T501d` (HEAD 38153d8 + the files below; `python tools/build_axiomc.py --out build`: stage1, stage2 and stage3
O1 built, fixed point `axiomc2 == axiomc3` OK, sha256 5c67d656ba3a8831, stage-0 guard OK). The main tree was not built or tested. All five
source/test files below are byte-identical (`cmp`) between the main tree and the snapshot.

## Cause
For a dynamically placed fn (`@addr(E) fn g`, `E` = `static_addr(S) + off` or `fn_addr(foo) + off`) the MIR builder already evaluates the hidden
`__ax_addr_<n>()` at `fn_addr(g)`, `addr_of(g)` and `g as usize` when `g` is named by a path. A function-pointer *value* (`let p = g; p as usize`)
goes through the cast in `exec_assign_cast`, which used `interp_fn_code_addr` / `interp_fn_from_code_addr`; these knew only constant placements
(`PlacementAddr.Const`, via `interp_find_placed_item`) and otherwise the synthetic `.text` address. So `(p as usize) == A` was false. (The
`fn_addr(foo) + 0x100` form passed only by accident: the synthetic stride of 0x100 per symbol coincided with the offset.)

## Change (`compiler/interp`, both `locks:` files)
- `value.ax`: `InterpCtx.fn_placed`, `fn_placed_count`, `fn_placed_cap` — arena array of `(address, function symbol)` `u64` pairs, zero-initialised
  in `interp_ctx_init`.
- `interp.ax`:
  - `interp_bind_item_placements` (T501b module initialiser, runs before the first top-level call) gets a second pass, after the dynamic statics are
    bound: for every top-level `HIR_ITEM_FN` whose `addr_src` is a hidden address function it evaluates that function once (`eval_call`) and records
    `(A, symbol)` with `interp_note_fn_placed` (first record per address wins, 0 is not recorded; an evaluation failure aborts like a failed static bind).
  - `interp_fn_code_addr` consults the table first (`interp_fn_placed_addr`), `interp_fn_from_code_addr` too (`interp_fn_placed_sym`), then the
    existing constant-placement / synthetic paths. Constant placements and ordinary functions are unchanged.
- Native is untouched.

## Tests
- `tests/run/unsafe/addr_native/dynamic_fn/static_addr_fn_ptr_identity.ax`: `xfail` and the `oracle-only` reason removed, `modes: interp native`,
  exact `// stdout: identity=1,1,1 call=105\n` (fn_addr, pointer value, `bump as usize`, call through the pointer).
- `.../static_addr_fn_ptr_call.ax`: now also asserts `(p as usize) == static_addr(S) + off`; `stdout: static_rel=1,1,105`; the "known open gap" comment is gone.
- `tests/conformance/p13/e13_1_unsafe_ffi_addr/req_owner_008_dynamic_addr_fn.ax`: adds `(sp as usize) == want` and a call through `sp`
  (`static_rel=1,1,1,1,1,1`); the "not part of the contract" comment is gone.
- An integer-to-function-pointer cast (`want as unsafe fn(..)`) is rejected by the type checker (`AX_TYPE_INVALID_CAST`, SPEC-03 has no such cast),
  so there is no `usize -> fn` leg; the oracle's existing `usize -> fn` mapping in `exec_assign_cast` now also understands the bound addresses but is
  not reachable from source.
- Mutation proof (snapshot only, file removed afterwards): `want = static_addr(ANCHOR) + 0x48` in a copy of the identity test: FAIL in interp, native and
  native-O1 (`identity=0,0,0`), so the identity assertions are live in all three legs.

## Results (snapshot `build-snap-T501d`, `--exclude-requires axiom0-internal --no-cache -j 2`)
- `axtest run/unsafe/addr_native/dynamic_fn` + the dynamic-fn conformance test: all PASS in interp, native and native-O1 (first run `TOTAL 27`, the only
  FAILs were the three legs of the identity test with the rejected cast, removed afterwards).
- `axtest run/unsafe conformance/p13 conformance/p11`: `TOTAL 463 PASS 462 FAIL 1`, `WEAK-NATIVE 0`. The one FAIL,
  `run/unsafe/oracle_ub_compiler_sites/no_typed_load_of_fresh_alloc.test`, was a 10 s `TIMEOUT` of a Python scan over every `compiler/**/*.ax` while the
  machine was also running other gates; it PASSes in isolation (`-j 1`) and passes inside the taskgate.
- `python tools/taskgate.py --task T501d --compiler build/axiomc2.exe -j 2 --no-cache --exclude-requires axiom0-internal --build-dir build`:
  exit 0, `TOTAL 1004 PASS 1004 FAIL 0 SKIP 0 XFAIL 0`, failing ids none, `BASELINE OK`, archcheck clean (252 files, 0 violations), smoke-check OK,
  `WEAK-NATIVE: 13 in the run; 0 in the task's own/changed tests`.
- No generator was run in the main tree; no bundle is edited or listed.

## Notes
- Impl/trait members cannot carry item-scope dynamic placements today, so only top-level fns are bound (same restriction as T501b for statics).
- The address is evaluated once at module initialisation; the MIR builder keeps evaluating `__ax_addr_<n>()` at the named-path sites. Both give the
  same value because `E` reads only place addresses / function code addresses, which are stable.

## Files changed
- compiler/interp/interp.ax
- compiler/interp/value.ax
- tests/run/unsafe/addr_native/dynamic_fn/static_addr_fn_ptr_identity.ax
- tests/run/unsafe/addr_native/dynamic_fn/static_addr_fn_ptr_call.ax
- tests/conformance/p13/e13_1_unsafe_ffi_addr/req_owner_008_dynamic_addr_fn.ax
- _workspaces/reports/T501d-report.md

STATUS: COMPLETE round=0
