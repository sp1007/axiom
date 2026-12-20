# T527 Report — E13.6 Oracle simulated address space & scriptable MMIO/UART/vector-table device model for `@at` / `@addr`

## Summary
Implemented the simulated address-space extensions and deterministic UART0 MMIO device model in `compiler/interp/` (`SPEC-55 AXS-ADR-024`, `ADR-0001 §4`, `REQ-OWNER-003`, `REQ-OWNER-008`) along with the `tests/run/fixed_addr_oracle/` oracle test suite (marked `// native-after: T528` per ADR-0005 §1).

### Key changes
1. **Simulated address `0x0` placement & UART0 MMIO device model** ([value.ax](file:///d:/projects/compiler/new%20lang/compiler/interp/value.ax)):
   - Added canonical UART0 MMIO constants (`INTERP_UART0_BASE = 0x40001000u64`, `INTERP_UART0_SIZE = 16u64`, register offsets `CTRL`/`STATUS`/`DATA`/`TX_STROBE`, and `INTERP_UART0_TX_READY = 1u32`).
   - Added `fixed_zero_mapped`, `uart_status_val`, `uart_status_reads`, `uart_tx_len`, and `uart_tx_buf: [256]u8` to `InterpCtx` and initialized them in `interp_ctx_init`.
   - Added `interp_register_fixed_ex(ctx, addr, size, allow_zero)` (`interp_register_fixed` delegates with `allow_zero = false`), setting `fixed_zero_mapped = true` only for explicit `@at(0x0)` placements (such as interrupt vector tables) and seeding `UART0.status` (`0x4000_1004`) to `TX_READY` (`1u32`) when mapped.
   - Updated `interp_validate_raw_ptr` to allow `addr == 0u64` only when `ctx.fixed_zero_mapped` is true (preserving null-deref UB trapping for all unplaced null accesses) and to invoke `interp_mmio_on_read` for fixed-address regions.
   - Added `interp_mmio_on_read` (returns deterministic `TX_READY` on `UART0.status` reads so polling loops terminate cleanly) and `interp_mmio_on_write` (records `UART0.data` writes into the deterministic TX transcript buffer `uart_tx_buf`).
2. **Constant `@at` / `@addr` static placement initialization, `@at(0x0)` round-trip, `MIR_VOLATILE_*` fixed-address routing & indirect placed-fn dispatch** ([interp.ax](file:///d:/projects/compiler/new%20lang/compiler/interp/interp.ax)):
   - Added `interp_write_placed_init` and `interp_bind_const_item_placement` (called from `interp_bind_item_placements`) to map and initialize constant `@at(A)` / `@addr(A)` `static` items before `main` runs, including scalars, `fn`/`const` item paths (storing `interp_fn_code_addr` for vector tables like `[timer_isr, nmi_isr]`), arrays, array repeats, tuples, and casts.
   - Updated `interp_addr_is_known` and `interp_check_int_to_ptr` so explicit initialized `@at(0x0)` static placements register cleanly in `ctx.fixed`.
   - Fixed `MIR_RVALUE_REF` so a place at the exact base of an `@at(0x0)` fixed-address region returns `0u64` instead of overwriting `synth == 0u64` with the backing host heap pointer.
   - Fixed `MIR_VOLATILE_LOAD` / `MIR_VOLATILE_STORE` so addresses present in `ctx.fixed` route through `interp_validate_raw_ptr` (instead of `interp_resolve_synth_ptr`, which returned raw unmapped integers as host pointers), and invoke `interp_mmio_on_write` on volatile stores to `UART0.data`.
   - Added `interp_fn_from_code_addr` fallback at indirect call dispatch sites in `interp.ax` so function pointers loaded from placed vector tables (e.g., `VECTORS[0]()` holding `0x2000_0000`) dispatch deterministically to the placed function.
3. **Oracle test suite** (`tests/run/fixed_addr_oracle/`, `// native-after: T528`):
   - [uart_mmio_poll.ax](file:///d:/projects/compiler/new%20lang/tests/run/fixed_addr_oracle/uart_mmio_poll.ax): UART0 MMIO register block (`ctrl`/`status`/`data`/`tx_strobe`), `while (UART0.status.val & TX_READY) == 0u32 {}` polling loop, byte TX loop, and `REQ-OWNER-008` round-trip address checks.
   - [vector_table_and_rom.ax](file:///d:/projects/compiler/new%20lang/tests/run/fixed_addr_oracle/vector_table_and_rom.ax): `@at(0x0000_0000)` vector table populated with `@at(0x2000_0000)` `timer_isr` and `@at(0x2000_1000)` `nmi_isr`, high-address `@at(0xFFFF_0400)` `rom_crc32` callback, indirect dispatch through `VECTORS[0]()`/`VECTORS[1]()` and function pointer, and exact `0x0`/`0x2000_0000`/`0x2000_1000`/`0xFFFF_0400` round-trip equality.
   - [dynamic_base_offset.ax](file:///d:/projects/compiler/new%20lang/tests/run/fixed_addr_oracle/dynamic_base_offset.ax): dynamic `@addr(base + 0x100)` placement derived from `fn_addr(timer_isr)` plus initialized constant `@addr(0x4000_2000)` static placement.
   - [volatile_uart_ops.ax](file:///d:/projects/compiler/new%20lang/tests/run/fixed_addr_oracle/volatile_uart_ops.ax): direct `volatile_load`/`volatile_store` on `UART0.status` and `UART0.data`.

## Files changed
- compiler/interp/interp.ax
- compiler/interp/value.ax
- tests/run/fixed_addr_oracle/dynamic_base_offset.ax
- tests/run/fixed_addr_oracle/uart_mmio_poll.ax
- tests/run/fixed_addr_oracle/vector_table_and_rom.ax
- tests/run/fixed_addr_oracle/volatile_uart_ops.ax

## Tests
- Snapshot `build-snap-T527/` (`python tools/build_axiomc.py --stage 3 --out build`):
  - `STAGE1 OK`, `SEED-A (O1) OK`, `STAGE2 (O1) OK`, `STAGE3 (O1) OK`
  - `FIXED-POINT (O1) OK`: `sha256(axiomc2_O1) == sha256(axiomc3_O1) == c11c1dd10e81c36b177329ea58f737412e749c614b02ffbc939ce661f58cb598` (12,244,480 bytes)
  - `STAGE0-GUARD OK` (6/6 smoke programs byte-identical)
- `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --filter run/fixed_addr_oracle --verbose`: **TOTAL 12 PASS 4 FAIL 0 SKIP 8 XFAIL 0** (`WEAK-NATIVE 0`; native legs SKIP: `native after T528`)
- `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --filter ui/fixed_addr`: **PASS 2/2**
- `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --filter run/unsafe --filter selfhost/interp`: **TOTAL 261 PASS 261 FAIL 0 SKIP 0 XFAIL 0** (`WEAK-NATIVE 0`)
- `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --smoke`: **TOTAL 59 PASS 59 FAIL 0 SKIP 0 XFAIL 0** (`WEAK-NATIVE 0`)
- `python tools/archcheck.py`: `279 files scanned, 0 violations`
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`

## Spec deviations
none

## Follow-ups
- Native x86-64 catch-up for `tests/run/fixed_addr_oracle/` is tracked by T528 (`// native-after: T528`).

STATUS: COMPLETE round=0
