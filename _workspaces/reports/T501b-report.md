# T501b report — oracle binds module-level dynamic `@addr` statics at module initialisation (invalid_fixed_addr)

Round 0. Built and tested in `build-snap-T501b` (HEAD 48cb03c + the files below; `axiomc2.exe` from `python tools/build_axiomc.py --out build`,
fixed point B==C OK, stage-0 guard OK). The main tree was not built or tested.

## Summary
T501a-QA N1: an item-scope `@addr(static_addr(S) + off) unsafe static mut X` whose address lies outside every live object compiled, but
the oracle reported `AX_UNSAFE_INTERP_UB invalid provenance` only at the first access (and not at all when `X` was never touched).
SPEC-50 AXS-UNS-024 rules 2/3 want the address evaluated when the declaration is bound (module initialiser for module-level ones) and
checked (`invalid_fixed_addr`).

Changes (both under `compiler/interp`, both `locks:` files):
- `interp.ax`
  - `interp_addr_is_known` (new): the "address is in a live allocation / host bytes of a live allocation / mapped fixed region, and
    partial-overlap flag" test, factored out of `interp_check_int_to_ptr` (which now calls it; behaviour unchanged).
  - `interp_bind_item_placement` (new): evaluates the hidden address function `__ax_addr_<n>` of an item-scope dynamic static once
    (`eval_call`), then applies the block-scope bind check: non-zero, aligned to `align_of<T>`, inside a live object or an existing fixed
    region; otherwise the region is mapped on demand (`interp_register_fixed`), and an address that cannot be mapped (inside the
    synthetic range, partial overlap) is `AX_UNSAFE_INTERP_UB` with `ub_kind = "invalid_fixed_addr"`, reported at the static's span.
  - `interp_bind_item_placements` (new): runs it for every `HIR_ITEM_STATIC` whose `addr_src` is a function (T501a: dynamic address), in
    item order.
  - `eval_call_into`: before the first top-level call (`call_depth == 0`, not comptime) the module initialiser runs once
    (`ctx.item_placements_bound`); if a bind fails, `main` does not run. It sits in `eval_call_into` (not in `interp_run_with_ctx`)
    because the driver's `session_run_interp_with_args` (`compiler/interp_opt/session.ax`, outside this task's paths) enters the oracle
    through `eval_call_into` directly and never through `interp_run_with_ctx`. A first attempt in `interp_run_with_ctx` had no effect for
    `axiomc run --interp`.
- `value.ax`: new `InterpCtx.item_placements_bound: bool` (zero-initialised, set false in `interp_ctx_init`).

Side effect (an improvement, not a regression): an item-scope dynamic static whose address is outside every live object but valid
(e.g. below the synthetic range) is now mapped at bind time like the block-scope form instead of failing with `invalid provenance` at
first access.

Native behaviour is unchanged (no hidden runtime checks in release native code; out of scope).

## Tests (new, `tests/run/unsafe/oracle_ub/`)
- `item_dynamic_addr_outside_object.ax` (`modes: interp`, `reason: oracle-only check`, `exit: 125`, stderr contains `AX_UNSAFE_INTERP_UB` and
  `invalid fixed address`): `@addr(static_addr(BUF) + 0x10000) unsafe static mut BAD: u32;` that `main` never touches. On the baseline
  compiler (axiomc1 built from HEAD sources) it printed `main reached` and exited 0 (FAIL); with the change it reports the bind error at
  the declaration, exit 125, `main` not run.
- `item_dynamic_addr_inside_object.ax` (`modes: interp native`, exact `// stdout: 20 7 1 1 21\n`): two overlays inside the live array
  `BUF` (`+ 8` as `u64`, `+ 16` as `u32`), writes visible in `BUF[1]`/`BUF[2]`, `static_addr(MID) == static_addr(BUF) + 8`,
  `addr_of(TAIL) == static_addr(BUF) + 16`. Passes interp, native and native-O1 (regression guard; it also passed before the change).

## Results (snapshot `build-snap-T501b`)
- `axtest --no-cache -j 2 run/unsafe/oracle_ub run/unsafe/fnptr_coercion` (stage-1 `axiomc1`): `TOTAL 168 PASS 168 FAIL 0`, `WEAK-NATIVE 0`.
- `python tools/taskgate.py --task T501b --changed @<4 files> --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2`:
  own 2 ids / 4 results all PASS; affected (interp row: `run/basic run/intrinsics run/async ui/async std/async conformance/p11 run/unsafe
  selfhost/interp` plus grep-derived ids) 401 ids / 921 results: 916 PASS, 1 XFAIL, 4 FAIL; smoke 35 ids all PASS; archcheck 0 violations;
  smoke-check OK; `WEAK-NATIVE 0 in the task's own/changed tests` (13 in the run belong to unchanged tests).
  The 4 FAILs were `selfhost/{driver,interp,interp_opt,obj_link_driver}/bundles_current.test`, a snapshot artefact: `taskctl snapshot`
  skips lock-only files (`compiler/interp/interp.ax`, `value.ax` were copied into the snapshot by hand, as the task says), so the bundles
  it regenerated predated my change. I regenerated the bundles inside the snapshot only (`bundles.regen(<snapshot>)`, 47 generators,
  164 files; no generator was run in the main tree and no bundle is listed or edited), and re-ran the four selfhost groups affected by
  the change with the current bundles: `axtest --no-cache -j 2 selfhost/interp/ selfhost/interp_opt/ selfhost/driver/
  selfhost/obj_link_driver/`: `TOTAL 30 PASS 30 FAIL 0`, `WEAK-NATIVE 0` (this includes the 6 ids the gate deferred to the periodic
  full run: `qa_driver_full_{interp,native}`, `qa_interp_opt_{interp,native}`, `qa_obj_link_driver_{diff,smoke}`, and the four
  `bundles_current` tests). All other selfhost groups the gate selected passed.
- Main-tree and snapshot copies of the 4 files below are byte-identical (`cmp`).

## Notes for the architect
- `compiler/interp_opt/session.ax` duplicates the interp entry (`session_run_interp_with_args`) instead of using `interp_run_with_ctx`; the
  new module-initialiser hook lives in `eval_call_into`, so both paths are covered. A later cleanup could make the session call
  `interp_run_with_ctx`.
- Item-scope dynamic statics inside impl/extern blocks are not possible, so only top-level items are bound.
- Spec text needs no change (AXS-UNS-024 rule 3, last bullet, is now implemented for module-level dynamic placements).

## Files changed
- compiler/interp/interp.ax
- compiler/interp/value.ax
- tests/run/unsafe/oracle_ub/item_dynamic_addr_outside_object.ax
- tests/run/unsafe/oracle_ub/item_dynamic_addr_inside_object.ax
- _workspaces/reports/T501b-report.md

STATUS: COMPLETE round=0
