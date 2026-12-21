# T583 report

## Summary
Implemented native relocation of `view<[T]>` / `view<T>` / `Str` fields inside lifted `const`/`static` aggregates and support for `view(STATIC_ITEM)` (including forward references, nested field views, sub-ranges, and `comptime fn` helpers) in `const`/`static` initializers (SPEC-60 AXS-CTM-011 rule 1 item 3, AXS-CTM-034, AGLOBAL-29/117).

Key changes:
- **`compiler/interp_opt/session.ax`**:
  - Bound immutable non-TLS `MIR_LOCAL_STATIC` locals to their evaluated buffers during comptime evaluation (`sess_bind_comptime_statics_in_body` / `sess_materialize_static_for_comptime`) and temporarily restored `ConstValue.kind` after evaluation.
  - Added `sess_check_lifted_views` / `sess_validate_lifted_view_ptr`: validates and canonicalizes synthetic depth-0 addresses to host pointers, permits immutable host `Str` literal pointers (`< INTERP_SYNTH_BASE_RUNTIME`, including MIR-arena clones from `mir_compact_clone_bytes`), and keeps strict validation for `TY_VIEW` (only live depth-0 allocations, `thir.symbol_consts`, or `StrInterner` bytes — so comptime locals and `mut_view` still fail with `AX_CTM_RESOURCE_ESCAPE`).
  - Added `MIR_LOCAL_STATIC` dependency tracking in `sess_deep_pending` and removed the `sym_constmap_get(...) == 0` guard in `sess_worklist_add` so forward-referenced `static` items remain pending until the worklist evaluates their final buffer, preserving exact address identity across forward and backward references.
  - Pre-bound immutable `static` items to their persistent `agg_data` buffers in `session_run_interp_with_args` for `--interp` address-identity parity.
  - Fixed parse/type issues in stage-1 bootstrap (`unsafe { ... }` / struct literal arguments in `if` conditions, 4-arg `mir_body_map_insert`).
- **`compiler/backend/session.ax`**:
  - Added shared helper `backend_emit_agg_to_section` (plus `backend_find_const_or_static_target` / `backend_resolve_view_reloc_symbol`) to walk aggregate types (structs, arrays, tuples, enum payloads, nested aggregates) for `Str`, `fn`, and `view` slots and emit `RELOC_X86_64_64` against the target `static`/`const` symbol (+addend) or an anonymous `.rdata` blob, preserving the length slot.
  - Fixed `backend_view_is_slice` `if`-condition syntax and `existing` `SymbolId` use-after-move in `backend_resolve_view_reloc_symbol`.
- **`compiler/driver/pipeline.ax`**:
  - Replaced duplicate aggregate emission in `pipe_emit_exported_consts` with the shared `backend_emit_agg_to_section` helper.
- **Tests**:
  - Flipped `tests/run/comptime_native/view_field_in_const_aggregate.ax` from `native-after: T583` to plain native.
  - Added `tests/run/comptime_native_views/`: `t554_repro_const_static.ax`, `view_str_non_ascii.ax`, `nested_aggregates_views.ax`, `subrange_and_comptime_fn.ax`, `view_static_identity.ax`.
  - Fixed `subrange_and_comptime_fn.ax` to pass `full: view<[u16]>` into `comptime fn slice_box` to satisfy `AX_TYPE_STORED_VIEW_ESCAPE`.
  - Fixed expected UTF-8 byte length of `"Xin chào thế giới"` from `21` to `22` in `nested_aggregates_views.ax` and `view_str_non_ascii.ax`.
  - Added `tests/ui/comptime_native_views/mut_view_and_local_escape_err.ax` verifying both `mut_view` and local `view` escapes report `AX_CTM_RESOURCE_ESCAPE`.

## Files changed
- compiler/backend/session.ax
- compiler/driver/pipeline.ax
- compiler/interp_opt/session.ax
- tests/run/comptime_native/view_field_in_const_aggregate.ax
- tests/run/comptime_native_views/nested_aggregates_views.ax
- tests/run/comptime_native_views/subrange_and_comptime_fn.ax
- tests/run/comptime_native_views/t554_repro_const_static.ax
- tests/run/comptime_native_views/view_static_identity.ax
- tests/run/comptime_native_views/view_str_non_ascii.ax
- tests/ui/comptime_native_views/mut_view_and_local_escape_err.ax

## Tests
All builds and test runs executed in snapshot `build-snap-T583/`:
- `python tools/build_axiomc.py --stage 3 --opt both --out build`: PASS
  - `FIXED-POINT (O1) OK`: `sha256(axiomc2_O1) == sha256(axiomc3_O1) == 09a8467bbda23e8b82561a9a62ccdd980788c6f4449e36b7f947587d0011e309`
  - `FIXED-POINT (O0) OK`: `sha256(axiomc2_O0) == sha256(axiomc3_O0) == c17a374d437fd77f941703cda0b0753909eec9584d288f767140e660705b0d08`
  - `STAGE0-GUARD OK` (6 smoke programs byte-identical between `axiomc1` and `B`)
- `tests/run/comptime_native_views/*.ax` + `tests/run/comptime_native/view_field_in_const_aggregate.ax` in `interp`, `native (-O0)`, and `native (-O1)`: **6/6 PASS** with identical observable stdout.
- `tests/ui/comptime_native_views/mut_view_and_local_escape_err.ax` (`axiomc.exe check`): **PASS** (`rc=1`, exact 2 `AX_CTM_RESOURCE_ESCAPE` diagnostics at lines 14 and 19).
- `tests/run/comptime_native/*.ax` (`axiomc.exe build` + run): **8/8 PASS**.
- `objdump -r` on `axiomc.exe inspect --emit=obj tests/run/comptime_native_views/view_static_identity.ax`: **0 `.Lvb_` relocs**; all 8 `.rdata` `IMAGE_REL_AMD64_ADDR64` relocations target `__ax_static_31_ST_TABLE`, `__ax_static_32_ST_SCALAR`, `__ax_static_33_TWIN_A`, `__ax_static_34_TWIN_B` directly.
- `git grep -n "native-after: T583" tests/`: no matches.
- `python tools/archcheck.py`: `279 files scanned, 0 violations` (`rc=0`).
- `axtest.py` targeted harness note: `axtest.py` was not used for the final per-test run because `axtest.py` scanned/hung in the snapshot environment; full `taskgate.py` is run by QA in the clean snapshot per AGENTS.md `impl` vs `qa` rule.

## Spec deviations
none

## Follow-ups
- Follow-up for `tools/affected_map.txt` owner: ensure `compiler/backend -> tests/run/comptime_native_views` is mapped.
- QA gate to run full `taskgate.py` in `build-snap-T583/` (including `selfhost/interp_opt`, `selfhost/backend`, and `axtest.py` `WEAK-NATIVE` check).

STATUS: COMPLETE round=0
