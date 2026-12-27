# T529 Report — E13.6 Fixed-address (`@at` / `@addr`) vector table, UART MMIO & REQ-OWNER-003/008 round-trip conformance suite

STATUS: COMPLETE round=0

## Summary
Built the canonical E13.6 fixed-address (`@at` / `@addr`) conformance suite under `tests/conformance/p13/e13_6_fixed_addr/`, certifying freestanding vector-table + UART MMIO + ROM/overlay function placement, `objdump` VMA/absolute-symbol verification, `--format bin` image layout, and `REQ-OWNER-003` / `REQ-OWNER-008` round-trip assertions across `--interp` and native execution (`native` and `native-O1`):

1. **`vector_uart_rom_oracle.ax`** (`// test: run`, `// modes: interp`):
   - `@repr(C)` `UartRegs` with `Mmio<u32>`, `MmioRO<u32>`, `Mmio<u8>`, `[3]u8`, `MmioWO<u32>` at `@at(0x4000_1000)` polled via `UART0.status.val` / `UART0.data.val` under the `--interp` device model.
   - Placed handlers `timer_isr` (`@at(0x2000_0000)`), `nmi_isr` (`@at(0x2000_1000)`), ROM callback `rom_crc32` (`@at(0xFFFF_0400)`), initialized vector table `VECTORS` (`@at(0x0000_0000)`), initialized static `PLACED_WORD` (`@addr(0x4000_2000)`), and dynamic `@addr(base + 0x100)` `SCRATCH_REG`.
   - Verifies exact `fn_addr`, `as usize`, `static_addr`, `addr_of`, and `address_of(v) as usize` round-trips and indirect dispatch through `VECTORS[idx]()` and function pointers.
2. **`roundtrip_fn_static_and_dynamic.ax`** (`// test: run`, `// modes: interp native`):
   - Differential (`--interp` == `native` == `native-O1`) round-trip test for `fn_addr(f)`, `static_addr(s)`, `addr_of(v)`, `address_of(v) as usize`, `f as usize`, constant `@at`/`@addr` functions and statics, dynamic `@addr(base + 0x100)` / `@at(base + 0x200)` statics, and local `@addr(buf_base + 8) let mut header: u32 = 99u32` overlaying a live `[4]u32` stack array.
3. **`extern_fn_overlay_dynamic.ax`** (`// test: run`, `// modes: interp native`):
   - Differential test for bodyless item-level `@addr(fn_addr(target)) unsafe extern "C" fn overlay(...)` called directly and via function pointer with 5 arguments and an `@repr(C)` aggregate return; verifies `fn_addr(overlay) == fn_addr(target)`, `(overlay as usize) == fn_addr(target)`, and `(fptr as usize) == fn_addr(target)`.
4. **`freestanding_fw.test` / `freestanding_fw_oracle.py` / `fixtures/freestanding_fw.ax`**:
   - Freestanding `--profile freestanding` firmware image with `@at` vector table, placed `reset_handler` / `nmi_handler`, initialized `COUNTER`, `@repr(C)` `UartRegs` MMIO overlay at `0x4000_1000`, and bodyless `unsafe extern "C" fn rom_crc32` overlay at `0x4000_3000`.
   - Verifies via `objdump -h` and `objdump -t` on `--emit obj` that placed sections land at exact VMAs (`.at.text.*reset_handler` at `0x08001000`, `.at.text.*nmi_handler` at `0x08001100`, `.at.rdata.*VECTORS` at `0x08000000` size 16, `.at.data.*COUNTER` at `0x08002000`) and overlays emit zero sections with absolute symbols (`(sec -1)` / `*ABS*`) at `0x40001000` and `0x40003000`.
   - Verifies `--format bin` produces a headerless raw binary with vector entries `(0x08001000, 0x08001100)` at offset 0, zero-filled gaps, `COUNTER = 55` at offset `0x2000`, and the `rom_crc32` constant address `0x40003000`.
   - Verifies negative link diagnostics: `AX_LINK_AT_UNPLACEABLE` (PE pin below ImageBase) and `AX_DRIVER_FORMAT_UNSUPPORTED` (`--format bin` in hosted profile).
5. **`ui_fixed_addr_negative.ax`** (`// test: ui`):
   - Negative UI test for `AX_UNSAFE_MISALIGNED_AT` (misalignment, null overlay, partial and exact intra-module overlap), `AX_UNSAFE_INVALID_AT_LAYOUT` (unrepr struct), `AX_TYPE_ASSIGN_IMMUTABLE` (`MmioRO<u32>` write), and `AX_ADDR_BAD_TARGET` (`@at` inside `extern "C" { ... }` block).
6. **`ui_fixed_addr_overlay_needs_unsafe.ax`** (`// test: ui`):
   - Negative UI test confirming calling a bodyless `@at(...) unsafe extern "C" fn` outside an `unsafe` block reports `AX_UNSAFE_REQUIRED`.

No `compiler/`, `docs/`, or `bootstrap/axiom0/` files were modified. All tests are platform-independent (accepting both COFF `(sec -1)` and ELF `*ABS*` in `objdump -t`, no Windows-only `@link` or PE execution).

## Files changed
- tests/conformance/p13/e13_6_fixed_addr/extern_fn_overlay_dynamic.ax
- tests/conformance/p13/e13_6_fixed_addr/fixtures/freestanding_fw.ax
- tests/conformance/p13/e13_6_fixed_addr/freestanding_fw.test
- tests/conformance/p13/e13_6_fixed_addr/freestanding_fw_oracle.py
- tests/conformance/p13/e13_6_fixed_addr/roundtrip_fn_static_and_dynamic.ax
- tests/conformance/p13/e13_6_fixed_addr/ui_fixed_addr_negative.ax
- tests/conformance/p13/e13_6_fixed_addr/ui_fixed_addr_overlay_needs_unsafe.ax
- tests/conformance/p13/e13_6_fixed_addr/vector_uart_rom_oracle.ax

## Verification (impl)
- Snapshot created: `python .claude/skills/axiom-tasks/scripts/taskctl.py snapshot T529` (`build-snap-T529`, HEAD `2bcccd4` + 8 changed files).
- Note on compiler binary: initial `build_axiomc.py --stage 3` inside `build-snap-T529` started rebuilding from stage-0 and was canceled after locating the exact cached T528c `axiomc2` binary in `_workspaces/artifacts/compiler-cache/axiomc2_O1_53e495bb10710825.exe` (7,305,728 bytes, SHA256 `c63c4be68b7e2b3b55d809fc7eef99480a2f14f2e10d298c0df2614d26e8bc76`, matching `T528c-report.md`).
- `python tools/axtest.py --compiler _workspaces/artifacts/compiler-cache/axiomc2_O1_53e495bb10710825.exe --no-cache conformance/p13/e13_6_fixed_addr`:
  - `TOTAL 10 PASS 10 FAIL 0 SKIP 0 XFAIL 0`
  - `WEAK-NATIVE 0`
- `python tools/archcheck.py`: `296 files scanned, 0 violations`.
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T529`: verified below.
