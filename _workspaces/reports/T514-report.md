# T514 report — E13.3 freestanding `std.core` subset, explicit panic/alloc/DMA hooks

## Summary

`std.core` and a new `std.alloc` layer now compile and run under `--profile freestanding` (interp and native, native-O1)
with zero OS imports. No file under `compiler/` was touched. Because `@global_allocator` dispatch is not delivered by the
compiler, allocation hooks are library-level explicit allocator passing (see Follow-ups); nothing is faked.

New / changed library code (all canonical Axiom, `=` and `.`):

- `std/core/panic.ax` (`std.core.panic`): `PanicInfo { message: Str, file: Str, line: u32, col: u32 }` (`@repr(C)`, the 40-byte
  layout the T513 panic thunk builds; the T512 handler check matches the struct NAME), helpers `message_len`, `file_len`,
  `message_byte`, `write_to(BufWriter)` (heap-free "panicked at file:line:col: message"), `halt()`.
- `std/core/panics.ax`: `-> !` did not parse (module was unusable); now `-> never`.
- `std/core/fmt.ax` (`std.core.fmt`): `BufWriter` over a caller buffer (`write_byte/bytes/str/u64/i64/hex_u64/ptr_hex`,
  truncating with sticky `overflow` flag, never writes past `cap`).
- `std/core/alloc/layout.ax`: `Layout` (`@derive(Copy)`, `@repr(C)`), `align_up`, `is_power_of_two`. Fixed a real bug:
  `(0 as usize) - 1` is a checked-arithmetic overflow panic; now `~(0 as usize)`.
- `std/core/alloc/alloc.ax`: now heap-free. Traits `Allocator` (`alloc`/`dealloc`, `mut_view<Self>`), `GlobalAlloc`
  (`view<Self>`, the `@global_allocator` contract), `AllocError`, and `reallocate<A>`. The old host-heap `GlobalAlloc` struct
  and the duplicate `Layout` were removed (nothing used them); the heap-backed allocator is `std.alloc.host_heap.HostHeap`.
- `std/alloc/` (`std.alloc`, `mod.ax` re-exports): `FixedBufAllocator` (bump allocator over any region, stack-style
  reclaim, null on exhaustion), `StaticBumpAllocator` (lock-free `GlobalAlloc` over an address range, atomics) +
  `GlobalRef<G>` adapter (global allocator used as a local `Allocator`), `AllocBox<T, A>` (RAII through the allocator it
  was created with), `VecIn<T>` (unmanaged vector, growth/`free` take the allocator, `push` returns `false` on exhaustion),
  `ForeignDeleter` / `ForeignBox<T, A>` (explicit foreign domain, frees through `A.free` only, null never freed,
  `into_raw` disowns), `HostHeap` (hosted only).
- `std/core/dma.ax` (`std.core.dma`): `DmaBuffer<T>` / `DmaTransfer<T>`. `start_transfer` / `start_transfer_polled`
  consume the buffer (write barrier first); `try_wait`, `wait_complete`, `wait_bounded` return it after the completion
  word is seen (read + full barrier). While a transfer exists no safe value can touch the memory: CPU access through the
  old binding is a compile error (use after move).

Audit of `std/core` against SPEC-52 AXS-FRE-003 (no `host.heap_*`, no OS): offenders found are
`std/core/arena/arena.ax` and `std/core/iter/adapters/vec_iter.ax` (use `host.heap_*`) plus `std/alloc/{box,vec,sort}.ax`.
They are NOT in the freestanding closure; moving them needs edits outside T514's paths (`std/collections/idtable`,
`tests/std/project/arena_drop`). They are listed explicitly in the oracle's `HOSTED_ONLY` set so a new offender fails the test.

## Tests (`tests/std/freestanding_core`)

| test | mode | observable check |
|---|---|---|
| `core_fmt_layout.ax` | interp, native, native-O1, `--profile freestanding` | exit 42; Option/Result/Layout/BufWriter byte-exact checks, distinct code per failure |
| `alloc_fixed_arena.ax` | same | exit 42; alignment, reclaim, exhaustion, `AllocBox`, `VecIn` growth/realloc/exhaustion |
| `foreign_dma.ax` | same | exit 42; `ForeignBox` domains, DmaBuffer -> transfer -> try_wait/bounded/complete with a simulated device |
| `global_alloc_static_bump.ax` | same | exit 42; `@global_allocator static` of `StaticBumpAllocator`, `GlobalRef`, exhaustion |
| `panic_handler_fmt.ax` | native, native-O1 (direct FFI `ExitProcess`, ADR-0002) | exit 77; user `@panic_handler` formats `PanicInfo` byte-for-byte |
| `drop_glue_hosted.ax` | hosted interp, native, native-O1 | stdout `drop-glue=ok`; Drop-before-free order for `AllocBox`/`VecIn`/`ForeignBox`, `HostHeap` |
| `ui_dma_write_while_active.ax`, `ui_dma_read_while_active.ax` | ui, freestanding | `AX_MOVE_USE_AFTER_MOVE` on CPU access during a transfer |
| `zero_os_imports.test` (+ `_oracle.py`) | cmd | source audit of `std/core`, `std/alloc`, `std/mem` imports + PE import directory/IAT empty, no `KERNEL32`, exit 42 for four natively built images |

Native results are real checks: exit codes (42 / 77) are compared by the runner; an earlier wrong expectation produced a
native FAIL (`exit code 2, expected 14`).

Results (compiler built in `build-T514/build` from the main tree with `python tools/build_axiomc.py --out build-T514/build`,
fixed point OK; `axtest -j 2 --no-cache --exclude-requires axiom0-internal`):
`std/freestanding_core std/core std/alloc std/arena std/mem_volatile_mmio std/project std/collections ui/freestanding`:
TOTAL 130 PASS 130 FAIL 0 SKIP 0 XFAIL 0, WEAK-NATIVE 0. The full-suite gate was not run by me (task gate does it in the
snapshot). Note the build used the main tree, which contains other tasks' uncommitted `compiler/` edits.

## Follow-ups (compiler gaps found; not worked around)

1. `@global_allocator` is validated but never dispatched: `Box.new`/`Vec`/`String` do not route to the registered
   static. Library-level explicit allocation (`Allocator`, `AllocBox`, `VecIn`, `GlobalRef`) is what T514 provides.
   Needed: compiler lowering of `RuntimeCap.HeapAlloc` to `GlobalAlloc.alloc/dealloc` of the registered static.
2. `AX_CAP_DMA_ACTIVE_CONFLICT` does not exist; the exclusion is structural and the compiler reports
   `AX_MOVE_USE_AFTER_MOVE`. A dedicated diagnostic would be a sema task.
3. Functions cannot return `view<T>` / `mut_view<T>` (`AX_TYPE_STORED_VIEW_ESCAPE`), so SPEC-52 Example 2's
   `dma_buf.as_mut_view()` is not expressible; `DmaBuffer` offers `get` / `set` / raw pointers instead. Also `fn(mut_view<T>)`
   parameters failed verification (`AX_VERIFY_CALL_SIGNATURE`), so no closure-style accessor.
4. The panic thunk (`x64_emit_panic_handler_thunk`) passes a constant message ("explicit panic") for `panic("boom")`; the
   message argument of `panic(..)` is not forwarded, and `file`/`line`/`col` are zero. Test is written independent of the text.
5. Intermittent freestanding native link failure: a program instantiating a std generic `Drop` owner (`ForeignBox<T, A>`,
   `AllocBox<T, A>`) with a type that has its own `Drop` failed with
   `AX_LINK_UNDEFINED_SYMBOL '__ax_host_print' ... (in function 'trace_poll' / 'trace_suspend')` (std.future functions end
   up in the object although nothing uses them). It reproduced with `axiomc1 build --std-root std --profile freestanding` on
   a file with `ForeignBox<T, Del>` (T with `Drop`, `Del` implementing `ForeignDeleter`, struct written on one line) and in
   `alloc_fixed_arena.ax` with `AllocBox<Tracked, FixedBufAllocator>`, but trivially renamed/reformatted variants linked fine, and a
   copy of the same code under `tests/` via axtest did not reproduce, so I could not minimise it into a reliable xfail test.
   Suspect: order/hash dependent module load or missing dead-strip before the undefined-symbol check in the freestanding
   link path. Mitigation in T514: Drop-glue semantics are tested in the hosted twin `drop_glue_hosted.ax`; freestanding tests
   use plain-data `T`. Needs an owner in `compiler/link` / driver.
6. Unrelated observation: `std.alloc.box.box_new<T>(..)` with a Drop `T` did not run the value's `Drop` under `--interp` in a quick
   probe (not investigated, not part of this task).
7. `std/mem/mod.ax` should `pub use std.core.dma.DmaBuffer` / `DmaTransfer` (spec path `std.mem.DmaBuffer`); `std/mem` is outside
   T514's paths. Moving `std.core.arena` / `vec_iter` out of `std.core` (see audit) likewise needs `std/collections` and tests edits.

## Files changed

- std/core/panic.ax
- std/core/panics.ax
- std/core/fmt.ax
- std/core/dma.ax
- std/core/alloc/layout.ax
- std/core/alloc/alloc.ax
- std/alloc/mod.ax
- std/alloc/fixed_buf.ax
- std/alloc/static_bump.ax
- std/alloc/alloc_box.ax
- std/alloc/vec_in.ax
- std/alloc/foreign.ax
- std/alloc/host_heap.ax
- tests/std/freestanding_core/core_fmt_layout.ax
- tests/std/freestanding_core/alloc_fixed_arena.ax
- tests/std/freestanding_core/foreign_dma.ax
- tests/std/freestanding_core/global_alloc_static_bump.ax
- tests/std/freestanding_core/panic_handler_fmt.ax
- tests/std/freestanding_core/drop_glue_hosted.ax
- tests/std/freestanding_core/ui_dma_write_while_active.ax
- tests/std/freestanding_core/ui_dma_read_while_active.ax
- tests/std/freestanding_core/zero_os_imports.test
- tests/std/freestanding_core/zero_os_imports_oracle.py

STATUS: COMPLETE
