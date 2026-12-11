# T514j report

## Summary
Replaced all raw-text scans in the driver's on-demand std/host-provider loader (`compiler/driver/pipeline.ax`) with token-based scans backed by the real lexer (`compiler.lex.scanner.ax_lex_into`), and hardened the std emission marker (`pipe_mark_body_std_refs` / `pipe_std_sym_mark_op`) to read `MirConst.sym` as a `SymbolId` only when `c.kind == MIR_CONST_FN` (in addition to keeping the `pipe_const_is_type_arg_builtin` guard).

Key changes:
- **Code-token cache (`PipeTokCache` / `PipeCodeToks`)**: Lexes each source text once per `pipeline_stage_source` run using `ax_lex_into` into a scratch interner and diagnostics sink (no second comment/string skipper; nested `/* ... */` comments, raw strings, byte/char literals and escapes follow SPEC-01 identically to the lex stage). Stores code tokens (`kind`, `start`, `end`) and pre-extracted `module <path>` declarations. Freed before leaving `pipeline_stage_source`.
- **Scans replaced in `compiler/driver/pipeline.ax`**:
  1. `sv_contains_host_str` (raw substring scan for `"host"`) → `pipe_ct_mentions_host` (scans word/label tokens only).
  2. `pipe_sv_contains_bytes` for `module std.core.cmp` / `module std.sync.atomic` declarations (`PIPE_CMP_MOD_DECL_DATA`, `PIPE_ATOM_MOD_DECL_DATA`) → `pipe_ct_declares_module_prefix` (checks lexed `module <path>` declarations).
  3. `pipe_sv_contains_bytes` for `std.core.cmp` references → `pipe_ct_path_contains` (scans lexed dotted code paths).
  4. `pipe_text_uses_atomic` + `pipe_sv_contains_ident` + raw `fence(` byte loop → `pipe_ct_uses_atomic` (checks lexed dotted paths for `std.sync.atomic`, word tokens for `Atomic*` / `CasResult` / `compiler_fence` / `spin_loop_hint` / `is_lock_free`, and `fence` immediately followed by `TOK_LPAREN`).
  5. `pipe_sv_contains_ident` for the prelude `poll` probe (`PIPE_POLL_IDENT_DATA`) → `pipe_ct_has_word`.
  6. `pipe_collect_module_headers` (line-based raw text scan with `pipe_kw_at` / `pipe_path_at` / `pipe_skip_line_attrs`) → reads pre-collected `TOK_KW_MODULE` dotted paths from `PipeCodeToks.mods`.
  7. `pipe_next_std_use` (line-based raw text scan with `pipe_skip_pub_vis` / `pipe_kw_at` / `pipe_path_at`) → scans `TOK_KW_USE` followed by `std.<path>` in code tokens.
  8. `pipe_collect_host_defs` (raw text scan for `fn __ax_host_`) → scans `TOK_KW_FN` followed by `TOK_IDENT` starting with `__ax_host_`.
  9. `pipe_collect_host_uses` (raw text scan for `host.`) → scans word `host` followed by `TOK_DOT` and a word token.
  10. `pipe_scan_next_tok` (hand-written comment/string/char skipper used by `pipe_text_mod_declares_item`) and the raw `pipe_sv_contains_bytes` pre-filter in `pipe_proj_mod_declares_item` → `pipe_ct_next` over `PipeCodeToks` and `pipe_ct_has_word` / `(*utoks).mods` check. (Also applied transitively to std files via `pipe_std_load_entry` and `pipe_add_host_providers`.)
  11. Removed dead raw-scan helpers: `sv_contains_host_str`, `pipe_sv_contains_ident`, `pipe_is_ident_byte`, `pipe_is_path_byte`, `pipe_is_blank_byte`, `pipe_kw_at`, `pipe_path_at`, `pipe_next_line`, `pipe_skip_blanks`, `pipe_skip_line_attrs`, `pipe_skip_pub_vis`, `pipe_scan_next_tok`, `pipe_text_uses_atomic`, and `PIPE_CMP_MOD_DECL_DATA` / `PIPE_ATOM_MOD_DECL_DATA` / `PIPE_ATOM_IDENT_DATA`. (`pipe_sv_contains_bytes` remains only for matching short target triple strings and already-tokenized word/path slices.)
- **Emission marker hardening (`compiler/driver/pipeline.ax`)**:
  - Added `pipe_const_names_symbol(ti, c)`: returns `c.kind == MIR_CONST_FN && !pipe_const_is_type_arg_builtin(ti, c)`.
  - Updated `pipe_std_sym_mark_op` to require `pipe_const_names_symbol`, so non-function constants (`MIR_CONST_INT`, etc.) carrying a `TypeId` in `sym` (e.g. `needs_drop<T>`, `drop_in_place<T>`, `size_of<T>`, `ptr_add<T>`, or any future builtin) are never interpreted as `SymbolId`s.
- **Tests**:
  - Added `tests/driver/std_loader_determinism/determinism.test` and `determinism_oracle.py`: compiles 3 programs (`hosted_print`, `atomic_user`, `freestanding_start`) across 6 variants (`base`, `line`, `line0`, `block`, `block0`, `literal` including nested block comments and raw strings) and asserts identical `--dep-file` loaded/probed std sets across all variants and byte-identical `--emit obj` across comment-only vs blank-twin variants.
  - Tightened `tests/link/freestanding_reachability/{alloc_box_vec_in_drop,foreign_box_layout_free_order,foreign_box_layout_two_owners}.ax` to load `std.future` via code (`use std.future.trace_poll`) and sweep 200 array types through `needs_drop<T>` / `size_of<T>` so their `TypeId`s overlap the `std.future.trace_*` `SymbolId` range.
  - Added `tests/link/freestanding_reachability/marker_fn_const_only_sweep.ax` (registered in `reachability_oracle.py`): sweeps 400 array types through `size_of<T>`, `needs_drop<T>`, and pointer `+` with `use std.future.trace_poll` loaded through code; asserts zero-import freestanding link, no `trace_*` symbols in the object, and exit 42.
  - Removed the obsolete raw-text-loader warning comment from `tests/link/freestanding_reachability/foreign_box_drop_repro.ax`.

## Files changed
- compiler/driver/pipeline.ax
- tests/driver/std_loader_determinism/determinism.test
- tests/driver/std_loader_determinism/determinism_oracle.py
- tests/link/freestanding_reachability/alloc_box_vec_in_drop.ax
- tests/link/freestanding_reachability/foreign_box_drop_repro.ax
- tests/link/freestanding_reachability/foreign_box_layout_free_order.ax
- tests/link/freestanding_reachability/foreign_box_layout_two_owners.ax
- tests/link/freestanding_reachability/marker_fn_const_only_sweep.ax
- tests/link/freestanding_reachability/reachability_oracle.py

## Tests
All builds and tests run in `build-snap-T514j` against `build-snap-T514j/build/axiomc2.exe`:
- **Stage-3 fixed-point build**: `python build-snap-T514j/tools/build_axiomc.py --stage 3 --out build-snap-T514j/build --root build-snap-T514j` → `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 8c6029d0b1365d97658f2960806739af15f2ca6ba6153ac91f395e51048ee908`.
- **Pre-fix failure proof (`std_loader_determinism` against pre-fix HEAD compiler `build-T514m/axiomc2.exe`)**:
  - `python build-snap-T514j/tests/driver/std_loader_determinism/determinism_oracle.py build-T514m/axiomc2.exe _workspaces/artifacts/t514j_prefix_tmp build-snap-T514j` → exit 1 (`STD-LOADER-DETERMINISM FAIL (3 of 3 programs)`):
    - `hosted_print`: `block` comment variant spuriously loaded `std/collections/hash_map.ax` and probed `std/` subdirs.
    - `atomic_user`: `line` comment variant failed to compile (`AX_NAME_UNRESOLVED`: `AtomicU32`, `Ordering`) because `// ... module std.sync.atomic` suppressed loading `std/sync/atomic.ax`.
    - `freestanding_start`: `line` comment variant spuriously loaded `std/core/host.ax` because `// print(...) and host.print(...)` matched `sv_contains_host_str`.
- **Revert-check rationale (`marker_fn_const_only_sweep.ax`)**: In `compiler/mir/builder.ax` (`is_type_arg_builtin`, line 14441), type-argument builtins emit `MIR_CONST_INT` with `sym.v = t_id.v`. `marker_fn_const_only_sweep.ax` loads `std.future` via `use std.future.trace_poll` and instantiates `size_of<T>`, `needs_drop<T>`, and pointer `+` over `[1]u8`..`[400]u8` so those `TypeId`s cover the `SymbolId`s of `std.future.trace_*`; if `pipe_std_sym_mark_op` reads `sym` from non-`MIR_CONST_FN` constants without the guard, `trace_*` is marked reachable and emitted, causing the freestanding link to fail on undefined `__ax_host_print` (and `reachability_oracle.py` to reject `trace_*` in the object).
- **New & tightened tests**: `python tools/axtest.py --compiler build/axiomc2.exe --filter std_loader_determinism --filter freestanding_reachability` → `TOTAL 32 PASS 32 FAIL 0 SKIP 0 XFAIL 0`.
- **Targeted acceptance groups**: `python tools/axtest.py --compiler build/axiomc2.exe --filter link/ --filter driver/ --filter run/global_allocator/ --filter std/freestanding_core/ --filter std/async/ --filter selfhost/bundles_current.test --filter selfhost/driver/` → `TOTAL 392 PASS 390 FAIL 2 SKIP 0 XFAIL 0`:
  - `conformance/p20/e20_1_build_graph_driver/e20_1_build_graph_driver_oracle.test`: passed on immediate re-run (`TOTAL 2 PASS 1 FAIL 1`; earlier failure was 60s subprocess timeout under heavy parallel sweep contention).
  - `link/dll/gnu_ld_run.test`: pre-existing unrelated failure in `tests/link/dll/gnu_ld_run_oracle.py` (outside T514j paths): 1341/1343 tests passed; only the 2 freestanding tests `tests/run/simd/fma_fallback/freestanding_f64x2.ax` and `freestanding_no_float_import.ax` (added by T472a with `--profile freestanding` and `@entry _start`) failed GNU `ld` linking against `axiom_rt.obj` (`undefined reference to main`).
- **Smoke suite**: `python tools/axtest.py --compiler build/axiomc2.exe --smoke` → `TOTAL 59 PASS 59 FAIL 0 SKIP 0 XFAIL 0`.
- **Layer & harness checks**:
  - `python build-snap-T514j/tools/archcheck.py` → `archcheck: 270 files scanned, 0 violations`.
  - `python .claude/skills/axiom-tasks/scripts/harness_check.py` → `HARNESS OK`.
  - `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T514j` → verified clean (all 9 files listed, 0 unlisted).

## Spec deviations
none

## Follow-ups
- `tests/link/dll/gnu_ld_run_oracle.py` should skip `--profile freestanding` tests under `tests/run/` (such as T472a's `tests/run/simd/fma_fallback/freestanding_*.ax`) which intentionally define `@entry _start` instead of `main`.

STATUS: COMPLETE round=0
