# T792 Report — Preserve `orig_item_name` across `thir_release_expr_tables`

## Summary
Fixed the T783 (`6dc89229`) DLL bare-export regression where `thir_release_expr_tables` freed `thir.expr_variants` before `pipe_emit_axmeta_section` and `build.lir_encode`, wiping `orig_item_name` mappings stored under tagged key `(item as usize) | 1usize` and causing disambiguated inherent `impl` methods with bare `@export` to export mangled internal names (`bare_impl_fn_2147483648` instead of `bare_impl_fn`).

## Changes
1. **`compiler/types/types.ax`**
   - Added dedicated `pub orig_item_names: PtrU32Map` field to `struct Thir`.
   - Initialized `thir.orig_item_names` in `thir_init`.
   - Freed `thir.orig_item_names` only in `thir_free` (kept alive across `thir_release_expr_tables`).
   - Updated `thir_set_orig_item_name` and `thir_get_orig_item_name` to use `thir.orig_item_names` with un-tagged key `item as usize` (safe since `PtrU32Map` tracks occupancy in a separate `states` array).
   - Updated the doc comment on `thir_release_expr_tables` to list `orig_item_names` among the preserved tables.
2. **`compiler/README.md`**
   - Updated the THIR arena/structure lifetime table (ADR-0064 D3) to list `orig_item_names` among the tables kept alive past `build.collect` for `build.lir_encode` / `build.obj_final` / `pipe_emit_axmeta_section`.

## Audit of `thir_set_mono_prepared` / `thir_is_mono_prepared` / `thir_get_mono_engine`
Checked all callers across `compiler/`:
- `compiler/driver/pipeline.ax:9920-9922` — called before `thir_release_expr_tables` (line 10179).
- `compiler/mir/builder.ax:913, 915, 13688, 13690, 15162, 15167, 20628, 20709, 21044, 21047, 21048` — called during MIR building (`build.collect`), before `thir_release_expr_tables`.
- `compiler/own/init.ax:1876-1877` — called during `STAGE_OWN`, before `build.collect` and `thir_release_expr_tables`.

No consumer calls `thir_is_mono_prepared` or `thir_get_mono_engine` after `thir_release_expr_tables`, so leaving them unchanged avoids unnecessary churn on `struct Thir`.

## Verification (in `build-snap-T792/`, HEAD `dee562e` + T792 changes)
- `python tools/build_axiomc.py --stage 3 --out build`:
  - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 9c273fba17e0e3fb797ec09c2e7bc0e1b6306936421bdec31392760825fca986 (12436480 bytes)`
  - `STAGE0-GUARD OK: axiomc1 and B produced byte-identical .exe on 6 smoke program(s)`
- `python tools/axtest.py --compiler build/axiomc2.exe -j 1 --no-cache link/dll/qa_dll_boundary.test link/dll/ perf/memory/phase_lifetimes`:
  - `TOTAL 12 PASS 12 FAIL 0 SKIP 0 XFAIL 0`
- `python tools/axtest.py --compiler build/axiomc2.exe -j 2 --no-cache --smoke`:
  - `TOTAL 59 PASS 59 FAIL 0 SKIP 0 XFAIL 0`
- `python tools/archcheck.py`: `279 files scanned, 0 violations`
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`

Full `taskgate.py` is deferred to the `qa` stage per `AGENTS.md`.

## Files changed
- compiler/types/types.ax
- compiler/README.md

STATUS: COMPLETE round=0
