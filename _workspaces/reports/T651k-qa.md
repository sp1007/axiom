# T651k QA Gate Report (Round 0)

## Summary
Audited `std/sys/linux/fiber.ax`, `compiler/driver/target_linux.ax`, and the WSL test suites under `tests/run/linux_fiber/` and `tests/link/fixed_addr_linux/`. Added adversarial WSL coverage for multi-thread `@thread_local` fiber handle isolation, `@at(A) fn` RWX placement/dispatch, address-in-use (`.text` shadow fallback), low-page (`< 64 KiB`) shadow fallback, and compile-time overlap diagnostics. Fixed missing `// test: helper` directives on the 4 `.ax` helper sources invoked by `.test` drivers, then ran full `taskgate.py` in `build-snap-T651k/` to green (`exit=0`, `318/318 PASS`).

## Adversarial Audit

### 1. `std/sys/linux/fiber.ax` (`AXS-ELFS-048`, `ADR-0068 D2`)
- **Disassembled `linux_fiber_switch` (224 bytes) & `linux_fiber_entry_stub` (6 bytes)** via `objdump -D -b binary -m i386:x86-64 -M intel`:
  - Saves all Axiom-preserved GPRs (`rbx, rbp, rsi, rdi, r12..r15`) at offsets `0x00..0x38`, caller `rsp = [rsp+8]` at `0x40`, return `rip = [rsp]` at `0x48`, and all 10 Axiom-preserved XMM registers (`xmm6..xmm15`) via `movups` at `0x50..0xE0` (exact 240-byte `LinuxFiberCtx` layout).
  - Restores all GPRs and `xmm6..xmm15` from `[rdx+...]`, then `mov rsp, [rdx+0x40]` and `jmp [rdx+0x48]`. Zero register clobbers across the switch.
  - `linux_fiber_entry_stub` (`mov rcx, r12; jmp r13`) tail-jumps to `linux_fiber_trampoline(slot)` with initial `rsp = (stack_base + total_stack) - 40`: since `stack_base` and `total_stack` are 4096-byte aligned, `rsp % 16 == 8` with 32 bytes of Axiom home area above it, matching the post-`call` ABI contract.
- **Guard page & cleanup**:
  - Allocates `PAGE_SIZE + align_up(reserve, PAGE_SIZE)` with `MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE | MAP_STACK` (`0x24022`), protects the lowest page `[stack_base, stack_base + 4096)` with `PROT_NONE`, and `munmap`s on `mprotect` failure or in `__ax_host_fiber_destroy`.
  - `__ax_host_fiber_destroy` rejects `FIBER_ST_RUNNING` (`-4`), clears `stack_base`/`stack_total`/`in_use` before `munmap`, preventing double-unmap or active-stack unmap.
- **Multi-thread isolation & panic containment**:
  - `FIBER_TABLE`, `FIBER_TABLE_CAP`, `FIBER_CUR`, `FIBER_ROOT_CTX` are `@thread_local`.
  - Handles encode `(tid << 31) | (gen << 16) | (idx + 1)` and `lookup_slot` validates `htid == current_tid()`, generation, bounds, and `in_use`.
  - `linux_fiber_register_panic_hook` uses an atomic state machine (`0 -> 1 -> 2`) to initialize the thread runtime first (`__ax_host_thread_current_id`) and chain `linux_fiber_panic_hook` ahead of `FIBER_PREV_PANIC_HOOK`.

### 2. Hosted `@at` Stubs in `compiler/driver/target_linux.ax`
- **Disassembled `__ax_linux_mmap_alloc` (83 bytes) & `__ax_linux_mmap_query` (499 bytes)**:
  - `__ax_linux_mmap_alloc`: returns `0` immediately on `MEM_RESERVE` (`r8 == 0x2000`); otherwise preserves `rdi` and `rsi` (Axiom callee-saved), rounds `size` up to 4 KiB, maps `prot == 0x40` to `PROT_READ|PROT_WRITE|PROT_EXEC` (`7`) and otherwise `PROT_READ|PROT_WRITE` (`3`), and invokes `SYS_mmap` (9) with `MAP_FIXED_NOREPLACE | MAP_ANONYMOUS | MAP_PRIVATE` (`0x100022`), `fd = -1`, `off = 0`. Kernel errors `>= 0xfffffffffffff001` return `0` (`NULL`).
  - `__ax_linux_mmap_query`: preserves all 8 Axiom-callee-saved GPRs (`rbx, rbp, rsi, rdi, r12..r15`), allocates a 4104-byte stack frame (16-byte aligned), probes the page with `SYS_mmap(..., MAP_FIXED_NOREPLACE)`. If the probe succeeds, it immediately `SYS_munmap`s the probe page and reports `MEM_FREE` (`0x10000`). On `-EEXIST` (`-17`), it marks `MEM_COMMIT` (`0x1000`), opens `/proc/self/maps` (`SYS_openat` with `AT_FDCWD`, `O_RDONLY | O_CLOEXEC`), retries `-EINTR`, streams lines across the 4 KiB buffer, parses lowercase hex `start-end perms`, and maps `rwx` -> `0x40`, `rw-` -> `0x04`, `r-x` -> `0x20`, `r--` -> `0x02`, `---` -> `0x01`, then closes the fd and returns `48`.
  - `linux_check_object` and `linux_prepare_object` rewrite only compiler-synthesized `KERNEL32.dll$VirtualAlloc` / `VirtualQuery` (never user-declared `@link` symbols) and remove all `KERNEL32.dll$` symbols from the emitted ELF (`readelf -sW` verified).
  - Windows output is untouched (no changes outside `std/sys/linux/fiber.ax` and `compiler/driver/target_linux.ax`).

### 3. Directive Fix & Adversarial Tests Added
- Initial `taskgate.py` run caught 4 missing `// test: helper` directives on `.ax` helper sources (`fiber_basic.ax`, `fiber_mt_isolation.ax`, `fixed_addr_rw.ax`, `fixed_addr_edge.ax`) that are driven by `.test` wrappers. Added `// test: helper` to all 4 files.
- Added `tests/run/linux_fiber/fiber_mt_isolation.ax` + `.test` (verifies cross-thread handle rejection `-4` for resume/destroy and independent per-thread fiber tables across 2 spawned OS threads + main thread at `-O0` and `-O1`).
- Added `tests/link/fixed_addr_linux/fixed_addr_edge.ax` and expanded `fixed_addr_linux.py` (verifies `@at(A) fn` RWX placement + direct/indirect call, address-in-use `.text` page shadow fallback without corrupting code, low-page `< 64 KiB` shadow fallback, and compile-time overlap diagnostic on `x86_64-linux`).

## Files changed
- `tests/run/linux_fiber/fiber_basic.ax`
- `tests/run/linux_fiber/fiber_mt_isolation.ax`
- `tests/run/linux_fiber/fiber_mt_isolation.test`
- `tests/run/linux_fiber/linux_fiber.py`
- `tests/link/fixed_addr_linux/fixed_addr_rw.ax`
- `tests/link/fixed_addr_linux/fixed_addr_edge.ax`
- `tests/link/fixed_addr_linux/fixed_addr_linux.py`

## Verification
- Full `taskgate.py` in `build-snap-T651k/` (`--cache-dir ../_workspaces/artifacts/compiler-cache`):
  - `TASKGATE T651k exit=0`
  - `axtest`: `TOTAL 318 PASS 318 FAIL 0 SKIP 0 XFAIL 0` (167 planned ids: own 4, affected 133, smoke 38; includes `fiber_basic.test`, `fiber_mt_isolation.test`, `fiber_stdlib_suite.test`, `fixed_addr_linux.test`, `selfhost/driver/*`, `std/fiber/*`)
  - `WEAK-NATIVE`: `0` in own/changed tests
  - `Baseline`: `BASELINE OK` (`Failing ids: none`)
  - `archcheck`: `294 files scanned, 0 violations`
  - `smoke-check`: `OK`
  - `memgate`: `PASS (5 workload(s), milestone M2)`

VERDICT: PASS round=0
