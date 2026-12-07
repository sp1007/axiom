# T509 Report — E13.2 std.mem.volatile, Mmio<T>/MmioRO<T>/MmioWO<T>, MaybeUninit<T>, bitfields & layout API

STATUS: COMPLETE round=0

## Summary
- Implemented `std/mem/mmio.ax`:
  - `Volatile<T>`, `Mmio<T>`, `MmioRO<T>`, `MmioWO<T>` (`@repr(transparent)` wrappers matching `compiler/mir/builder.ax` volatile/MMIO lowering) with `new`, `read`, `write`, `modify`, `as_ptr`, `as_mut_ptr`.
  - `RegBits` trait and `impl<T: RegBits>` bitmask helpers (`set_bits`, `clear_bits`, `test_bits`) for `Volatile<T>`, `Mmio<T>`, and `MmioRO<T>` (`test_bits`) across `u8`, `u16`, `u32`, `u64`, `usize`.
  - Multi-bit register helpers `extract_bits_u32`, `insert_bits_u32`, `extract_bits_u64`, `insert_bits_u64`.
  - Primitive volatile/unaligned/barrier declarations (`volatile_load`, `volatile_store`, `volatile_copy`, `volatile_set_memory`, `read_unaligned`, `write_unaligned`, `compiler_fence`, `memory_barrier`, `read_barrier`, `write_barrier`).
- Implemented `std/mem/manually_drop.ax`:
  - `@repr(transparent) pub union ManuallyDrop<T>` suppressing automatic `Drop` elaboration (`needs_drop<ManuallyDrop<T>>() == false`) with `new`, `into_inner`, `as_ptr`, `as_mut_ptr`, `drop`, and `take`.
- Implemented `std/mem/maybe_uninit.ax`:
  - `@repr(transparent) pub union MaybeUninit<T>` with `uninit`, `zeroed`, `new`, `write`, `as_ptr`, `as_mut_ptr`, `assume_init`, and `assume_init_drop`.
- Implemented `std/mem/mod.ax`:
  - Re-exports `std.core.mem` (`size_of`, `align_of`, `needs_drop`, `address_of`, `address_of_mut`, `ptr_copy`, `ptr_copy_nonoverlapping`, `ptr_write_bytes`, `drop_in_place`, `swap`, `replace`, `drop`, `forget`), `std.mem.mmio`, `std.mem.maybe_uninit`, and `std.mem.manually_drop`.
  - Added `stride_of<T>()`, `offset_of_ptr<T, F>(base, field)`, `zeroed<T>()`, `bitcast<From, To>(v)`, `bitcast_aligned<From, To>(v)`, and `bitcast_unchecked<From, To>(v)`.
- Added unit and differential tests in `tests/std/mem_volatile_mmio/`:
  - `mem_volatile_mmio_run.ax` (`--interp`, native `-O0`, native `-O1`)
  - `bitcast_size_mismatch_panic.ax` (`--interp`, native `-O0`, native `-O1`)
  - `bitcast_align_mismatch_panic.ax` (`--interp`, native `-O0`, native `-O1`)
  - `compile_live_mem.test` (direct `axiomc check` on all `std/mem/*.ax` modules)

## Files changed
- std/mem/manually_drop.ax
- std/mem/maybe_uninit.ax
- std/mem/mmio.ax
- std/mem/mod.ax
- tests/std/mem_volatile_mmio/bitcast_align_mismatch_panic.ax
- tests/std/mem_volatile_mmio/bitcast_size_mismatch_panic.ax
- tests/std/mem_volatile_mmio/compile_live_mem.test
- tests/std/mem_volatile_mmio/mem_volatile_mmio_run.ax

## Verification
- `python tools/build_axiomc.py --out build-T509 --stage 3`: `FIXED-POINT (O1) OK` (`sha256=fd156cd2474c0892`).
- `python tools/axtest.py --compiler build-T509/axiomc2.exe --build-dir build-T509 --exclude-requires axiom0-internal std/mem_volatile_mmio run/volatile`: `TOTAL 13 PASS 13 FAIL 0 SKIP 0 XFAIL 0`.
- `python tools/axtest.py --compiler build-T509/axiomc2.exe --build-dir build-T509 --exclude-requires axiom0-internal --smoke`: `TOTAL 59 PASS 59 FAIL 0 SKIP 0 XFAIL 0`.
- `python tools/archcheck.py`: `260 files scanned, 0 violations`.
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T509`: `0 REFUSED`.
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`.
