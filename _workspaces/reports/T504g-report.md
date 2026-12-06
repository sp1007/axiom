# T504g Report — Retire hosted bootstrap limit on placed `@addr`/`@at` `fn` values in `static` and `const` initialisers

STATUS: COMPLETE round=1

## Summary

Retired `BOOTSTRAP-SHORTCUT(T504g)` (`ADR-0055 D2`, `SPEC-50 AXS-UNS-027`). In `--profile hosted` native builds, defined `@addr(E)` / `@at(E)` functions used as function-pointer values in scalar or aggregate `static`, `static mut`, and `const` initialisers now yield their placed address `A = E` (`(slot as usize) == fn_addr(f) == A`) and remain callable through `slot(...)`, matching `--interp` (`INV-ORACLE-002`).

### Changes Implemented
1. **Hosted `static` / `static mut` initialisers & startup relocation (`compiler/backend/session.ax`, `compiler/lir/builder.ax`, `compiler/driver/pipeline.ax`)**:
   - Added `backend_is_hosted_placed_fn` and `backend_ensure_data_section` in `compiler/backend/session.ax`; updated `backend_emit_one_static_item` so any `static` whose scalar or aggregate initialiser transitively contains a defined `@addr`/`@at` `fn` (when `!fixed_unhosted`) is emitted into writable `.data` even when `is_mut == false`, and records each `(target_sym, byte_offset, fn_sym_v)` slot in `LirPlacedSlotList`.
   - Added `LirPlacedSlotReloc`, `LirPlacedSlotList`, `lir_placed_slot_list_push`, `lb_is_entry_or_main_fn`, `lb_call_init_placed_fn_slots`, and `lir_build_placed_slots_init_helper` in `compiler/lir/builder.ax` (with `backend_lower_placed_slots_init_helper_to_mc_checked` in `compiler/backend/session.ax` and emission of `SYM_LOCAL` `__ax_init_placed_fn_slots` in both `compiler/backend/session.ax` and `compiler/driver/pipeline.ax`).
   - Before user `main` / `@entry` executes (when `!fixed_unhosted` and `placed_count > 0`), `__ax_init_placed_fn_slots()` relocates every recorded placed-`fn` slot through `lb_fn_value` (evaluating `A = E`, installing the 12-byte RWX trampoline at `[A, A + 11]` whenever reservable/RWX, and storing `A` into the slot). Modules with no placed functions emit nothing.
   - Updated `lb_cache_note_placed` (`compiler/lir/builder.ax`) to include all defined (`body != 0`) `@addr`/`@at` functions — including literal `@addr(C) fn` — so the per-module `__ax_redirect_placed_callee` helper (`T504f`) covers literal placed functions referenced from `static`/`const` initialisers even if `[C, C + 11]` cannot host a trampoline.
   - Kept `fixed_unhosted` (`--profile freestanding` / `kernel` / `system`, `T528`) untouched (zero startup relocation).
2. **Scalar and aggregate `const` initialisers (`compiler/mir/builder.ax`, `compiler/interp_opt/session.ax`, `compiler/backend/session.ax`)**:
   - Allowed `TY_FN` in `session_is_valid_const_type` (`compiler/interp_opt/session.ax`) so scalar and aggregate `const` items of function-pointer type are accepted (while preserving existing `AX_TYPE_UNSUPPORTED_IN_BOOTSTRAP` checks for payloaded enum / raw-pointer `const` items).
   - Preserved `MIR_CONST_FN` identity in `compiler/mir/builder.ax` when lowering scalar `const` items (and associated `const`s) of `TY_FN` from `thir.symbol_consts`, and prevented direct call lowering (`C()`) from overwriting the resolved target `fn` `SymbolId` with the `const` item's own `SymbolId`.
   - Extended `ConstTableEntry`, `are_const_tables_identical`, and `backend_emit_const_tables_ex` (`compiler/backend/session.ax`) to use `find_agg_reloc_locations`, emit `RELOC_X86_64_64` relocations for `TY_FN` slots, move hosted tables containing placed `fn`s to writable `.data` (sharing `data_sec_id_v` with `pipe_emit_statics`), and register their placed-`fn` slots in `placed_slots` for startup relocation. Preserved the original 9-argument `pub fn backend_emit_const_tables(...)` as a forwarding wrapper to `backend_emit_const_tables_ex` (fixing QA `round=0` F-1 for `tests/selfhost/backend/qa_backend_interp.ax` with zero lock widening), and updated `compiler/backend/session.ax` and `compiler/driver/pipeline.ax` call sites to `backend_emit_const_tables_ex`.
3. **Specification update (`spec/SPEC-50-unsafe-ub-ffi.md`)**:
   - Updated `AXS-UNS-027` (retiring `BOOTSTRAP-SHORTCUT(T504g)` without renumbering `AXS-UNS-026` or `AXS-UNS-027`) and cross-references in `## Tóm tắt`, `AXS-UNS-023(c)`, and `AXS-UNS-025` rule 2.
4. **Tests (`tests/run/unsafe/addr_native/static_const_placed_fn/`)**:
   - Added 4 run tests (`modes: interp native`, exact `stdout:`, `0 WEAK-NATIVE`) covering scalar `static`/`static mut`, aggregate `static` (`[N]fn`, `@repr(C)` struct, tuple, enum payload), scalar & aggregate `const` (including chained `const`, `[N]fn`, `@repr(C)` struct, tuple, nested `[2]ConstPair`, and dedup non-conflation), and table-only placed functions across all 4 `@addr`/`@at` forms (literal, const-expr, `fn_addr`, `static_addr`).

## Verification

- **Stage-3 isolated build (`python tools/build_axiomc.py --out build-T504g --stage 3`)**:
  - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 6b48e84eecf214fd2505a6c14dc220c54800768b080648a9979c362e542072a1` (`10173440` bytes)
  - `STAGE0-GUARD OK: axiomc1 and B produced byte-identical .exe on 6 smoke program(s) (O1, incl. Xin chào thế giới)`
- **Selfhost bundle regen + Targeted `axtest.py`** (`selfhost/backend/qa_backend_interp.ax run/unsafe/addr_native/static_const_placed_fn` on `build-T504g/axiomc2.exe` with `--exclude-requires axiom0-internal`):
  - `bundles regen: 47 generator(s), 163 file(s), 27.7s`
  - `TOTAL 15 PASS 15 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0` (all 3 modes `[interp]`, `[native]`, `[native-O1]` pass for `qa_backend_interp.ax` and all 4 `static_const_placed_fn` tests).
- **`archcheck.py`**: `archcheck: 253 files scanned, 0 violations`
- **`taskctl.py changes T504g`**: 0 `REFUSED` (all 10 changed files + reports cleanly staged)
- **`harness_check.py`**: `HARNESS OK`

## Files changed

- compiler/backend/session.ax
- compiler/driver/pipeline.ax
- compiler/interp_opt/session.ax
- compiler/lir/builder.ax
- compiler/mir/builder.ax
- spec/SPEC-50-unsafe-ub-ffi.md
- tests/run/unsafe/addr_native/static_const_placed_fn/aggregate_static_tables.ax
- tests/run/unsafe/addr_native/static_const_placed_fn/scalar_and_aggregate_const.ax
- tests/run/unsafe/addr_native/static_const_placed_fn/scalar_static_and_mut.ax
- tests/run/unsafe/addr_native/static_const_placed_fn/table_only_placed_fn.ax
