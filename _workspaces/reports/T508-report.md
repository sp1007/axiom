# T508 Report — E13.2 — MIR/LIR/x64 volatile load/store/fence lowering, non-tearing width guarantees & unaligned codegen

STATUS: COMPLETE round=0

## Summary

Implemented all E13.2 MIR, verifier, `-O1` optimizer, `--interp`, LIR, and x86-64 codegen requirements from `SPEC-51` (`AXS-MEM-001`..`005`, `AXS-MEM-023`) within the `SPEC-00 §9` self-host subset:

1. **MIR Volatile, Unaligned & Hardware Barrier Lowering (`compiler/mir/`)**:
   - Added `MIR_VOLATILE_LOAD`, `MIR_VOLATILE_STORE`, `MIR_VOLATILE_COPY`, `MIR_VOLATILE_SET`, `MIR_UNALIGNED_LOAD`, `MIR_UNALIGNED_STORE`, and `MIR_HW_FENCE` (`MIR_HW_FENCE_MFENCE`/`LFENCE`/`SFENCE`) carried on `MIR_STMT_ATOMIC` in `mir.ax`/`mod.ax` so all sync-barrier, effect, drop, and async lowering passes preserve ordering.
   - Lowered `volatile_load`, `volatile_store`, `volatile_copy`, `volatile_set_memory`, `read_unaligned`, `write_unaligned`, `memory_barrier`, `read_barrier`, `write_barrier`, `compiler_fence`, and `Volatile<T>` / `Mmio<T>` / `MmioRO<T>` / `MmioWO<T>` field reads/writes/compound assignments in `compiler/mir/builder.ax`.
   - Extended deterministic padding zero-initialization in `compiler/mir/builder.ax` to cover `@align(N)` structs alongside `@repr(C)` and `@repr(packed)`.
   - Updated `compiler/mir/async_lower.ax` for liveness, move tracking, and local remapping across the new opcodes.
2. **Verifier, `-O1` Optimizer & `--interp` Oracle (`compiler/verify/`, `compiler/opt/`, `compiler/interp/`)**:
   - Accepted and checked operand/destination initialization and ownership for all new MIR volatile/unaligned/barrier opcodes in `compiler/verify/verifier.ax`.
   - Preserved all operand uses and non-elision barrier semantics in `compiler/opt/dce.ax` and `compiler/opt/inline/mod.ax`.
   - Implemented `--interp` execution with alignment validation (`type_align` for volatile, `1` for unaligned/copy/set) and overlap-safe `volatile_copy` in `compiler/interp/interp.ax`.
3. **LIR Lowering & Printing (`compiler/lir/`)**:
   - Added `LIR_ORDER_LFENCE` and `LIR_ORDER_SFENCE` in `compiler/lir/lir.ax`/`mod.ax` and printed `load.volatile.b<N>`, `store.volatile.b<N>`, `load.unaligned`, `store.unaligned`, `atomic_fence lfence;`, and `atomic_fence sfence;`.
   - Lowered volatile loads/stores with `LIR_MEM_FLAG_VOLATILE` and exact `bit_width`, unaligned loads/stores with `mem_align = 1`, hardware fences to `LIR_INST_FENCE`, and shared overlap-safe byte-copy/set loops (`lb_emit_byte_copy_loop`, `lb_emit_byte_set_loop`) between `volatile_copy`/`volatile_set_memory` and `ptr_copy`/`ptr_write_bytes` in `compiler/lir/builder.ax`.
   - Compacted `lir_print_vec_inst` in `compiler/lir/lir.ax` and byte-push runs in `compiler/mir/mir.ax` to keep `axiomc_bundle.ax` safely below frozen `axiom0`'s 65,535 `.text` relocation cap (`STAGE0-GUARD OK`).
4. **x86-64 Exact-Width Non-Tearing & Fence Codegen (`compiler/target/x64/`, `tests/encode/axiom/gnu_as_vectors.ax`)**:
   - Added `X64_MI_SFENCE` (`0F AE F8`), `X64_MI_LFENCE` (`0F AE E8`), `x64_sfence`, and `x64_lfence` in `encode.ax`/`mod.ax`/`frame.ax`, regenerated `tests/encode/axiom/gnu_as_vectors.ax`, and verified `encode/encode_tables_current.test`.
   - Updated `compiler/target/x64/isel.ax` (O0 and O1) to bracket volatile loads/stores with `X64_MI_COMPILER_BARRIER`, mark volatile-accessed stack slots as escaped and epoch barriers in `isel_opt_analyze` (preventing CSE, store forwarding, and dead-store elimination at `-O1`), emit single exact-width `MOV` (`1/2/4/8` bytes) and `MFENCE`/`SFENCE`/`LFENCE`, and guard ZST accesses.
5. **Tests (`tests/lir/volatile/`, `tests/run/volatile/`)**:
   - `tests/lir/volatile/volatile_ops_lir.ax`, `volatile_ops_lir.test`, `volatile_o1_non_elision.test`: verify exact-width `load.volatile.b8/16/32/64`, `store.volatile.b8/16/32/64`, `load.unaligned`, `store.unaligned`, `compiler_fence`, `atomic_fence seq_cst/lfence/sfence`, and MMIO field projections at both `-O0` and `-O1`.
   - `tests/run/volatile/volatile_and_unaligned_run.ax`: verifies volatile 1/2/4/8-byte scalars (`u8`/`u16`/`u32`/`u64`/`f32`/`f64`), overlap-safe `volatile_copy`, `volatile_set_memory`, `Mmio`/`MmioRO`/`MmioWO`/`Volatile` field projections, `read_unaligned`/`write_unaligned` at odd offsets, `@repr(packed)` field reads/writes, and deterministic padding zero-initialization in `--interp`, `[native]`, and `[native-O1]` (`WEAK-NATIVE 0`).

## Verification

- Stage-3 fixed-point build (`python tools/build_axiomc.py --root build-T508/wt --out build-T508 --stage 3`):
  - `FIXED-POINT (O1) OK`: `sha256=e378fd9ced8f68731f9fa47cce2858dc0128909fe252bb05ca97c4daa4fdab89` (`10,470,400` bytes).
  - `STAGE0-GUARD OK`: `axiomc1` and `B` produced byte-identical `.exe` on 6 smoke programs (`O1`, incl. `Xin chào thế giới`).
- Targeted `axtest.py` (`build-T508/axiomc2.exe`):
  - `lir/volatile run/volatile ui/layout run/unsafe encode/encode_tables_current.test`: `263/263 PASS`, `0 FAIL`, `WEAK-NATIVE 0`.
  - `--smoke`: `56/56 PASS`, `0 FAIL`.
- `python tools/gen_encode_tests.py check`: `OK encode tables current (10211 vectors)`.
- `python tools/archcheck.py`: `256 files scanned, 0 violations`.
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T508`: `0 REFUSED`.
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`.

## Files changed

- compiler/interp/interp.ax
- compiler/lir/builder.ax
- compiler/lir/lir.ax
- compiler/lir/mod.ax
- compiler/mir/async_lower.ax
- compiler/mir/builder.ax
- compiler/mir/mir.ax
- compiler/mir/mod.ax
- compiler/opt/dce.ax
- compiler/opt/inline/mod.ax
- compiler/target/x64/encode.ax
- compiler/target/x64/frame.ax
- compiler/target/x64/isel.ax
- compiler/target/x64/mod.ax
- compiler/verify/verifier.ax
- tests/encode/axiom/gnu_as_vectors.ax
- tests/lir/volatile/volatile_o1_non_elision.test
- tests/lir/volatile/volatile_ops_lir.ax
- tests/lir/volatile/volatile_ops_lir.test
- tests/run/volatile/volatile_and_unaligned_run.ax
- _workspaces/reports/T508-report.md
