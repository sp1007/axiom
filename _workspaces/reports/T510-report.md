# T510 Report — E13.2 Raw memory, volatile, MMIO, union & layout-control conformance suite

STATUS: COMPLETE round=0

## Summary

Added the E13.2 conformance test suite under `tests/conformance/p13/e13_2_volatile_mmio_layout/` covering:
1. Volatile load/store ordering, non-tearing widths (`u8`, `u16`, `u32`, `u64`, `usize`, `i32`, `f32`, `f64`, `bool`), `volatile_copy` (including overlapping forward/backward), `volatile_set_memory`, `compiler_fence`, `memory_barrier`, `read_barrier`, `write_barrier`, and `-O1` non-elision/non-coalescing/non-hoisting.
2. `Volatile<T>`, `Mmio<T>`, `MmioRO<T>`, `MmioWO<T>` (`read`, `write`, `modify`, `set_bits`, `clear_bits`, `test_bits`, `as_ptr`, `as_mut_ptr`, direct field projection lowering, bitfield helpers `extract_bits_u32`/`insert_bits_u32`/`extract_bits_u64`/`insert_bits_u64`, and negative UI tests rejecting `MmioRO` writes and `MmioWO` reads).
3. Untagged `union` single-field initialization, safe field writes, `unsafe` field reads, `ManuallyDrop<T>` in unions, `@repr(packed)` / `@repr(packed(N))` / `@align(N)` / `@repr(C)` size/align/stride/offset checks, `read_unaligned`/`write_unaligned`, and negative UI tests for `AX_TYPE_UNION_NON_COPY_FIELD`, `AX_TYPE_UNION_INIT_FIELD_COUNT`, `AX_UNSAFE_REQUIRED`, `AX_TYPE_INVALID_ALIGN`, `AX_TYPE_CONFLICTING_REPR`, `AX_TYPE_UNALIGNED_PACKED_REF`, and `AX_TYPE_ADDR_SPACE_MISMATCH`.
4. `MaybeUninit<T>`, `ManuallyDrop<T>`, `zeroed<T>`, `bitcast<From, To>`, `bitcast_aligned<From, To>`, `bitcast_unchecked<From, To>`, `size_of`/`align_of`/`stride_of`/`offset_of_ptr`, and negative panic tests for `bitcast` size mismatch and `bitcast_aligned` alignment mismatch.

## Verification

- `python tools/axtest.py --compiler build-T541/axiomc2.exe --exclude-requires axiom0-internal conformance/p13/e13_2_volatile_mmio_layout`: `TOTAL 24 PASS 24 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`.

## Files changed

- tests/conformance/p13/e13_2_volatile_mmio_layout/bitcast_align_mismatch_panic.ax
- tests/conformance/p13/e13_2_volatile_mmio_layout/bitcast_size_mismatch_panic.ax
- tests/conformance/p13/e13_2_volatile_mmio_layout/maybe_uninit_manually_drop_bitcast.ax
- tests/conformance/p13/e13_2_volatile_mmio_layout/mmio_wrappers_and_bitfields.ax
- tests/conformance/p13/e13_2_volatile_mmio_layout/ui_mmio_ro_wo_rejected.ax
- tests/conformance/p13/e13_2_volatile_mmio_layout/ui_packed_align_and_addr_space.ax
- tests/conformance/p13/e13_2_volatile_mmio_layout/ui_union_rules.ax
- tests/conformance/p13/e13_2_volatile_mmio_layout/ui_union_unsafe_reads.ax
- tests/conformance/p13/e13_2_volatile_mmio_layout/union_packed_align_and_unaligned.ax
- tests/conformance/p13/e13_2_volatile_mmio_layout/volatile_non_elision_o1.ax
- tests/conformance/p13/e13_2_volatile_mmio_layout/volatile_ordering_and_barriers.ax
