# T651k — E16.9 — Linux fibers and `@at` mapping in hosted programs

STATUS: COMPLETE round=0

## Summary
1. Implemented `std/sys/linux/fiber.ax` (`AXS-ELFS-048`, `ADR-0068 D2`):
   - Stack allocation via `SYS_mmap` (9) + `PROT_NONE` guard page via `SYS_mprotect` (10), freed via `SYS_munmap` (11).
   - Context switch (`linux_fiber_switch`, `@naked`) saves and restores ALL Axiom-preserved registers per ADR-0068 D2 (240-byte save area): `rbx`, `rbp`, `rsi`, `rdi`, `r12..r15`, `rsp`, `rip`, and `xmm6..xmm15`.
   - Per-thread slot table (`@thread_local`), handle validation `(tid << 31) | (gen << 16) | (idx + 1)`, nested fiber support, and panic containment chained in front of `std.sys.linux.thread`'s panic hook (`__ax_panic_hook_set`).
2. Implemented hosted `@at` mapping on Linux in `compiler/driver/target_linux.ax`:
   - Replaced compiler-synthesized `KERNEL32.dll$VirtualAlloc` / `KERNEL32.dll$VirtualQuery` calls in `linux_prepare_object` with verified x86-64 Linux stubs (`__ax_linux_mmap_alloc`, `__ax_linux_mmap_query`) using `SYS_mmap` with `MAP_FIXED_NOREPLACE` (`0x100022`) and `/proc/self/maps` permission inspection.
   - Zero Windows symbols (`KERNEL32.dll$`, `VirtualAlloc`, `VirtualQuery`) remain in emitted Linux ELF binaries.
   - No edits to `compiler/lir/builder.ax` or `compiler/driver/stages/` were needed; Windows output is unchanged.
3. Removed `fiber_*` and hosted `@at` entries from the `AXS-ELFS-058` rejection list in `compiler/driver/target_linux.ax` (`lx_check_decls`, `linux_scan_body`, `lx_intrinsic_feature`, `lx_std_feature`, `linux_check_object`).
4. Added WSL test suites:
   - `tests/run/linux_fiber/`: `fiber_basic.ax` (yield-outside-fiber, ping-pong, nested fibers, preserved GPR+XMM6..XMM15 register check, panic containment at `-O0` and `-O1`) and `stdlib_suite` (9 `tests/std/fiber/src/*.axsrc` tests on `x86_64-linux`).
   - `tests/link/fixed_addr_linux/`: `fixed_addr_rw.ax` (initialized `@at` placement, unmapped `@at` overlay via `MAP_FIXED_NOREPLACE`, dynamic `@addr(base)` aliasing on live memory, and `readelf -sW` hygiene check at `-O0` and `-O1`).

## Files changed
- `std/sys/linux/fiber.ax`
- `compiler/driver/target_linux.ax`
- `tests/run/linux_fiber/fiber_basic.ax`
- `tests/run/linux_fiber/fiber_basic.test`
- `tests/run/linux_fiber/fiber_stdlib_suite.test`
- `tests/run/linux_fiber/linux_fiber.py`
- `tests/link/fixed_addr_linux/fixed_addr_rw.ax`
- `tests/link/fixed_addr_linux/fixed_addr_linux.py`
- `tests/link/fixed_addr_linux/fixed_addr_linux.test`

## Verification
- Stage-3 fixed-point build in `build-snap-T651k/`: `BUILD-AXIOMC OK` (`sha256(axiomc2_O1) == sha256(axiomc3_O1) == 17ed60a374a46b526ea0e952b4fc1aa054e402671c7ed86372bdc27b5d523000`, 7,222,272 bytes, `STAGE0-GUARD OK` on 7 smoke programs).
- `tests/run/linux_fiber` (`basic`, `-O0` and `-O1`, WSL): `LINUX-FIBER basic PASS`.
- `tests/run/linux_fiber` (`stdlib_suite`, 9 `std/fiber` tests, `-O1`, WSL): `LINUX-FIBER stdlib_suite PASS`.
- `tests/link/fixed_addr_linux` (`-O0` and `-O1`, WSL + `readelf -sW` check): `LINUX-FIXED-ADDR PASS`.
- `tools/axtest.py --compiler build/axiomc.exe --smoke` (in `build-snap-T651k/`): `TOTAL 61 PASS 61 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`).
- `tools/archcheck.py`: `294 files scanned, 0 violations`.
- `taskctl.py changes T651k`: exit 0 (9 changed files + report).
- Note: Full `taskgate.py` is reserved for QA per `AGENTS.md`.
