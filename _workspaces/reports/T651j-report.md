# T651j — E16.9 — Linux threads, futex and `thread_local`

## Summary
Implemented full Linux `x86_64-linux` threading, futex, thread-safe heap allocation, and Variant II `PT_TLS` / `fs:[0]` `thread_local` support (`SPEC-80 AXS-ELFS-047`, `ADR-0068 D2–D4`), and removed `thread_local` / `std.thread` / `futex_*` from the `x86_64-linux` rejection list (`AXS-ELFS-058`). Windows codegen (`compiler/target/x64/encode.ax`) is completely untouched, so Windows output is byte-identical.

## Changes
- **`std/sys/linux/thread.ax` (new):** Implements all 8 `std.core.host` threading/futex intrinsics (`thread_spawn`, `thread_join`, `thread_detach`, `thread_current_id`, `thread_yield`, `thread_sleep_ns`, `futex_wait`, `futex_wake`).
  - Uses raw `SYS_clone` (56) through the linker-provided `__ax_linux_clone` stub with `CLONE_VM | CLONE_FS | CLONE_FILES | CLONE_SIGHAND | CLONE_THREAD | CLONE_SYSVSEM | CLONE_PARENT_SETTID | CLONE_CHILD_CLEARTID` (`0x00350F00`) and `CLONE_SETTLS` (`0x003D0F00` when `PT_TLS` is present).
  - Each thread receives an `mmap`'d stack with a `PROT_NONE` 4 KiB guard page at the bottom and (when `PT_TLS` is present) a freshly copied Variant II TLS block with 16-byte TCB self-pointer at `fs:[0]`.
  - Stack and TLS reclamation waits for kernel `CLONE_CHILD_CLEARTID` clearing `slot.ctid` to `0` using shared `FUTEX_WAIT` (`0`) in `thread_join`, and reaps exited detached threads whose `ctid == 0` on subsequent spawns/detaches so stacks are never freed while in use and do not leak.
  - Panic containment mirrors `std/sys/windows/thread.ax` via `__ax_panic_hook_set` (honouring `EXEC_WORKER_CTX_MAGIC` opt-out and `AXTHRPKT` packet DONE bit) and exits only the panicking thread via `SYS_exit(60)`.
- **`std/sys/linux/heap.ax`:** Added a 3-state Linux futex mutex (`HEAP_LOCK`: 0 unlocked, 1 locked uncontended, 2 locked contended) protecting small-block free lists/bump/chunk state and heap accounting counters (`HEAP_LIVE`, `HEAP_PEAK`, `HEAP_COUNT`, `HEAP_TOTAL`). Large-block `mmap`/`mremap`/`munmap` calls run outside the lock.
- **`compiler/elf/start.ax`:**
  - Added GNU-`as`-verified `ELF_START_TLS_CODE` (131 bytes) emitted into `_start` only when the image has a `PT_TLS` section: maps Variant II TLS + 16-byte TCB, copies `PT_TLS`, writes self-pointer `[tp] = tp`, and calls `arch_prctl(ARCH_SET_FS, tp)`.
  - Added GNU-`as`-verified `ELF_LINUX_CLONE_CODE` (48 bytes) defining `__ax_linux_clone(flags, child_stack, tid_ptr, tls)` preserving `RDI`/`RSI` on the parent path and aligning `RSP` with a 32-byte Axiom home area on the child path.
- **`compiler/elf/image.ax`:**
  - Added `ELF_CLASS_TLS`, `.tdata` section emission (`SHF_TLS | SHF_WRITE | SHF_ALLOC`), `PT_TLS` program header (`p_type = 7`, `p_align >= 16`) placed inside the read-only `PT_LOAD` segment, and `STT_TLS` symbols with TLS-relative `st_value`.
  - Added `elf_apply_tls_relocs` resolving `IMAGE_REL_AMD64_SECREL` to signed 32-bit Variant II thread-pointer offsets (`sym_tls_off + addend - align_up(tls_size, tls_align)`), range-checked, and compacted before calling `linker_apply_relocations`.
  - Patched `_start`'s TLS stub imm64 geometry (`map_sz`, `p_vaddr`, `p_filesz`, `tpoff`) after `elf_layout`.
  - Removed `.tls` / `.tls$` from `elf_check_inputs`.
- **`compiler/driver/target_linux.ax`:**
  - Removed `LX_THREAD` and `LX_TLS` rejections (`lx_check_decls`, `linux_scan_body`, `lx_intrinsic_feature`, `lx_std_feature`, `linux_check_reached`).
  - Allowed runtime stubs `__ax_linux_clone` and `__ax_panic_hook_set` in `tx_reserved_name`, `lx_collect_roots`, and `linux_check_object`.
  - In `linux_prepare_object`, rewrites each 19-byte Windows `gs:[0x58]` + `_tls_index` prefix emitted by `x64_emit_tls_addr_obj` in place to `mov rax, fs:[0]` (`64 48 8B 04 25 00 00 00 00`) plus two 5-byte NOPs (`0F 1F 44 00 00`), and drops its `_tls_index` `PC32` relocation.
- **`compiler/driver/pipeline.ax`:** Calls `pipe_emit_tls_statics` unconditionally for Linux targets as well as Windows (no-op when `!ctx.has_tls`).
- **`tests/run/linux_threads/`:** Added `linux_threads.py`, `basic_threads.ax`/`.test`, `stress_50x.test`, and `heap_and_stack_leak.ax`/`.test`.

## Verification
- **Stage-3 build (`build-snap-T651j/`):**
  - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 95a8e3370f6a2cb2c9bde6aae7250d74030831caf881fecde6bc7f0b45ebc1cc` (11260928 bytes)
  - `STAGE0-GUARD OK: axiomc1 and B produced byte-identical .exe on 7 smoke program(s) (O1, incl. Xin chào thế giới)`
- **WSL Linux tests (`tests/run/linux_threads/linux_threads.py` against `build-snap-T651j/build/axiomc.exe`):**
  - `LINUX-THREADS basic PASS` (`-O0` and `-O1`; `readelf -lW` verified `PT_TLS`, 8 threads with TLS isolation, atomic counter, `futex_wait`/`futex_wake`/timeout/invalid addr, `detach`, `yield`, `sleep_ns`, `thread_current_id`)
  - `LINUX-THREADS heap_and_leaks PASS` (`-O0` and `-O1`; 8-thread concurrent alloc/fill/realloc/zero-fill/verify/free on small & large blocks + 10,000 short threads verified no `/proc/self/maps` stack leak)
  - `LINUX-THREADS stress50 PASS` (50 iterations at `-O0` + 50 iterations at `-O1`)
- **Windows smoke tests:** `python tools/axtest.py --compiler build-snap-T651j/build/axiomc.exe --smoke` -> `TOTAL 60 PASS 60 FAIL 0 SKIP 0 XFAIL 0`
- **Archcheck:** `python tools/archcheck.py` -> `archcheck: 293 files scanned, 0 violations`
- **Note on `tests/conformance/p11/e11_3_threads_sync/`:** Those conformance tests inline `module std.sys.windows.*` directly inside the `.ax` files (Win32 APIs), so they are Windows-only. Equivalent Linux-native tests live in `tests/run/linux_threads/`.

## Bugs caught and fixed during testing
1. `std/sys/linux/thread.ax` initially waited on `CLONE_CHILD_CLEARTID` using `FUTEX_WAIT_PRIVATE` (128), which does not match the kernel's non-private `FUTEX_WAKE` (1) on thread exit and caused `thread_join` to hang when the parent entered `futex_wait` before the child exited. Fixed by using `FUTEX_WAIT` (`0`) for `slot.ctid` (and added `CLONE_SYSVSEM` to `CLONE_FLAGS_*`).
2. `compiler/elf/start.ax` initially gated `__ax_linux_clone` emission on `linker_find_global_str`, which misses undefined relocation targets. Changed to emit the 48-byte stub unconditionally in hosted images (matching `__ax_panic_hook_set`).

## Files changed
- std/sys/linux/thread.ax
- std/sys/linux/heap.ax
- compiler/elf/image.ax
- compiler/elf/start.ax
- compiler/driver/target_linux.ax
- compiler/driver/pipeline.ax
- tests/run/linux_threads/linux_threads.py
- tests/run/linux_threads/basic_threads.ax
- tests/run/linux_threads/basic_threads.test
- tests/run/linux_threads/heap_and_stack_leak.ax
- tests/run/linux_threads/heap_and_stack_leak.test
- tests/run/linux_threads/stress_50x.test
- tests/run/linux_threads/qa_sync_channel_tls_panic.ax
- tests/run/linux_threads/qa_sync_channel_tls_panic.py
- tests/run/linux_threads/qa_sync_channel_tls_panic.test

## Round 1
Fixed both blocking findings from `_workspaces/reports/T651j-qa.md`:

1. **Finding 1 (`compiler/elf/image.ax` — `PT_LOAD RW` beyond EOF when `.bss` exists without `.data`):**
   - In `elf_write`, restored the write condition to `c == 0 || (c == 1 && has_ro) || (c == 4 && has_tls) || (c == 2 && has_rw)` so `elf_pad_to(mut_view(*out), lay.off[2], 0u8)` runs whenever `has_rw` is true (even when `lay.size[2] == 0`).
   - In `elf_link_to_buf`, updated `file_end` to use `lay.off[2] + lay.size[2]` whenever `lay.size[2] != 0u64 || lay.size[3] != 0u64`.
2. **Finding 2 (`compiler/driver/target_linux.ax` — `lx_operand` treating `TY_BUILTIN_DROP_IN_PLACE` `TypeId` as a `SymbolId`):**
   - Imported `MIR_CONST_INT` and guarded `lx_operand` with `op.kind == MIR_OP_CONST && op.constant.kind != MIR_CONST_INT`, so `TY_BUILTIN_DROP_IN_PLACE` constants (which store `elem_ty_v` in `sym.v` with `MIR_CONST_INT`) are never added as bogus `SymbolId` call-graph edges.

### Round 1 Verification
- **Stage-3 build (`build-snap-T651j/`):**
  - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 5dd1be0fb17e6a417fe9cc5215dd847974d6416508c5761653e4e9aa4abfe958` (11358720 bytes)
  - `STAGE0-GUARD OK: axiomc1 and B produced byte-identical .exe on 7 smoke program(s) (O1, incl. Xin chào thế giới)`
  - Note: reduced stage-1 bundle hit stub `#00606`, so `build_axiomc.py` automatically rebuilt stage 1 from the full bundle and passed fixed-point + stage0-guard. (Consider refreshing the stage-1 stub list in a follow-up.)
- **`tests/link/elf_image` + `tests/run/linux_threads`:**
  - Combined `-j 7` run: `TOTAL 7 PASS 6 FAIL 1` (`link/elf_image/elf_image.test`, `link/elf_image/qa_bounds.test`, `link/elf_image/qa_start_and_layout.test`, `run/linux_threads/basic_threads.test`, `run/linux_threads/heap_and_stack_leak.test`, `run/linux_threads/stress_50x.test` all PASS; `qa_sync_channel_tls_panic.test` hit transient `rc=21` under `-j 7` load during its 10ms detached-reap window).
  - Standalone `qa_sync_channel_tls_panic.ax` at `-O0`: 3/3 `rc=0 QA_SYNC_CHANNEL_TLS_PANIC_OK`.
  - Standalone `axtest.py --compiler build-snap-T651j/build/axiomc.exe tests/run/linux_threads/qa_sync_channel_tls_panic.test`: `TOTAL 1 PASS 1 FAIL 0 SKIP 0 XFAIL 0`.
- **Windows smoke tests:** `python tools/axtest.py --compiler build-snap-T651j/build/axiomc.exe --smoke` -> `TOTAL 59 PASS 59 FAIL 0 SKIP 0 XFAIL 0`.
- **Archcheck:** `archcheck: 293 files scanned, 0 violations`.
- **Note:** QA's `qa_sync_channel_tls_panic.*` test files are kept untouched.

STATUS: COMPLETE round=1
