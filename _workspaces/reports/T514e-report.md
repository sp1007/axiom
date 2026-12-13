# T514e report

## Summary
Completed E13.3 stdlib layering for freestanding execution (SPEC-52 `AXS-FRE-003`, `AXS-FRE-005`, `AXS-FRE-051` Example 2; ADR-0058 D5):

1. **`std.mem` DMA re-exports (`std/mem/mod.ax`)**:
   - Re-exported `pub use std.core.dma.DmaBuffer` and `pub use std.core.dma.DmaTransfer` so `use std.mem.DmaBuffer` resolves directly while preserving the canonical `std.core.dma` type identity matched by `AX_CAP_DMA_ACTIVE_CONFLICT`.
2. **`DmaBuffer.as_view` & `DmaBuffer.as_mut_view` (`std/core/dma.ax`)**:
   - Added `pub fn as_view(self: view<DmaBuffer<T>>) -> view<T>` and `pub fn as_mut_view(self: mut_view<DmaBuffer<T>>) -> mut_view<T>` (AXS-CAP-010), enabling safe CPU view/mutable-view access while the CPU owns the buffer and statically keeping `self` borrowed until the returned view goes out of scope.
3. **`std.core.atomic` module (`std/core/atomic.ax`)**:
   - Created `std/core/atomic.ax` re-exporting all lock-free atomic items from `std.sync.atomic` (`Ordering`, `CasResult`, `Atomic`, `fence`, `compiler_fence`, `spin_loop_hint`, `is_lock_free`, `AtomicBool`, `AtomicI8..Isize`, `AtomicU8..Usize`, `AtomicPtr`). Kept canonical definitions in `std/sync/atomic.ax` because `compiler/mir/builder.ax` matches `module std.sync.atomic` for `@lang("atomic")` lowering; both `std.core.atomic.*` and `std.sync.atomic.*` work with zero OS dependencies.
4. **Moved host-heap modules out of `std.core` into `std.alloc`**:
   - Moved `std/core/arena/arena.ax` -> `std/alloc/arena.ax` (`module std.alloc.arena`) and removed `std/core/arena/`.
   - Re-exported `pub use std.alloc.arena.Arena` from `std/alloc/mod.ax` (as named in SPEC-52 `AXS-FRE-003`).
   - Moved `std/core/iter/adapters/vec_iter.ax` -> `std/alloc/vec_iter.ax` (`module std.alloc.vec_iter`).
   - Grepped `compiler/` and `tests/selfhost/`: zero imports of `std.core.arena` or `std.core.iter.adapters.vec_iter`, so no deprecated `std.core` re-export shim was needed.
   - Updated importers: `std/collections/idtable/id_table.ax`, `tests/std/project/arena_drop/src/main.ax`, and `tests/std/project/arena_drop_oracle.py` (which stages `std/alloc/arena.ax` into the test project).
5. **Freestanding tests & zero-OS-imports oracle (`tests/std/freestanding_core/`)**:
   - Switched `foreign_dma.ax`, `ui_dma_read_while_active.ax`, and `ui_dma_write_while_active.ax` to `use std.mem.DmaBuffer` / `std.mem.DmaTransfer`; added `as_mut_view()` / `as_view()` checks in `foreign_dma.ax`.
   - Switched `global_alloc_static_bump.ax` to `use std.core.atomic.Atomic`.
   - Added `spec52_example2_dma.ax`: SPEC-52 Example 2 (`StaticBumpAlloc`, `@global_allocator`, `ForeignBox<T, FirmwarePoolDeleter>`, `run_dma_cycle(DmaBuffer<[64]u32>)` using `as_mut_view()`, plus simulated device completion word and `std.core.atomic.Atomic`/`Ordering`), compiling with `--profile freestanding`, running in interp/native/native-O1 with `exit: 42`, and verified for zero OS imports.
   - Updated `zero_os_imports_oracle.py`: removed `std/core/arena/arena.ax` and `std/core/iter/adapters/vec_iter.ax` from `HOSTED_ONLY`, added `std/alloc/arena.ax` and `std/alloc/vec_iter.ax` to `HOSTED_ONLY`, added an explicit assertion that no `std/core/` file other than `std/core/host.ax` may appear in `HOSTED_ONLY`, and added `spec52_example2_dma.ax` to `IMAGES`.

## Files changed
- std/mem/mod.ax
- std/core/dma.ax
- std/core/atomic.ax
- std/core/arena/arena.ax
- std/core/arena/README.md
- std/core/iter/adapters/vec_iter.ax
- std/alloc/arena.ax
- std/alloc/vec_iter.ax
- std/alloc/mod.ax
- std/collections/idtable/id_table.ax
- tests/std/project/arena_drop/src/main.ax
- tests/std/project/arena_drop_oracle.py
- tests/std/freestanding_core/foreign_dma.ax
- tests/std/freestanding_core/global_alloc_static_bump.ax
- tests/std/freestanding_core/spec52_example2_dma.ax
- tests/std/freestanding_core/ui_dma_read_while_active.ax
- tests/std/freestanding_core/ui_dma_write_while_active.ax
- tests/std/freestanding_core/zero_os_imports_oracle.py

## Tests
All built and run inside `build-snap-T514e/`:
- `python tools/build_axiomc.py --out build --stage 3`: `FIXED-POINT (O1) OK` (`sha256=30778089fe2c2b7d02d802657e79e7732e344f1db802081978cb770386074914`), `STAGE0-GUARD OK`, `BUILD-AXIOMC OK`.
- `python tools/axtest.py --compiler build/axiomc.exe --no-cache --filter std/freestanding_core --verbose`: `TOTAL 26 PASS 26 FAIL 0 SKIP 0 XFAIL 0` (includes `spec52_example2_dma.ax` [interp/native/native-O1], `foreign_dma.ax`, `ui_dma_*`, and `zero_os_imports.test`).
- `python tools/axtest.py --compiler build/axiomc.exe --no-cache --filter std/project --verbose`: `TOTAL 2 PASS 2 FAIL 0 SKIP 0 XFAIL 0`.
- `python tools/axtest.py --compiler build/axiomc.exe --no-cache --filter std/collections --verbose`: `TOTAL 14 PASS 14 FAIL 0 SKIP 0 XFAIL 0`.
- `python tools/axtest.py --compiler build/axiomc.exe --no-cache --filter std/arena --verbose`: `TOTAL 17 PASS 17 FAIL 0 SKIP 0 XFAIL 0`.
- `python tools/axtest.py --compiler build/axiomc.exe --smoke`: `TOTAL 57 PASS 57 FAIL 0 SKIP 0 XFAIL 0`.
- `python build-snap-T514e/tools/archcheck.py`: `271 files scanned, 0 violations`.
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`.
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T514e`: exit 0 (18 files + report staged; 3 expected outside-paths warnings for `std/alloc/arena.ax`, `std/alloc/vec_iter.ax`, and `tests/std/project/arena_drop_oracle.py`, none overlapping any other running task).

## Spec deviations
- In `tests/std/freestanding_core/spec52_example2_dma.ax`, indexing into `mut_view<[64]u32>` / `view<[64]u32>` is written `(*cpu_view)[0]` / `(*ro)[0]` (explicit deref) because Axiom does not auto-deref `view<[N]T>`/`mut_view<[N]T>` on `[]` indexing (`AX_TYPE_CANNOT_INDEX`); struct literals use `field: val` per current parser syntax.

## Follow-ups
- None.

STATUS: COMPLETE round=0
