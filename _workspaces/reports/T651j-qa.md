# T651j QA Report — E16.9 Linux threads, futex and `thread_local`

## Round 0

### Gate Summary
- **Result:** **FAIL** (2 blocking regressions/bugs found in T651j's owned paths; core Linux threading/TLS/heap implementation is otherwise solid).
- **Changed-file check (`taskctl.py changes T651j`):** exit 0, 0 `REFUSED` lines (13 files staged before QA test additions).
- **Stage-3 build (`build-snap-T651j/`, `build_locked.py python tools/build_axiomc.py --stage 3`):** PASS, warning-free.
  - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 2b70e7dff30697669188608b3515426aa513cf3a0bb4baf63093d4ba9db97230` (11,358,208 bytes).
  - `STAGE0-GUARD OK: axiomc1 and B produced byte-identical .exe on 7 smoke program(s) (O1, incl. Xin chào thế giới)`.
- **Archcheck:** `archcheck: 293 files scanned, 0 violations` (exit 0).
- **Memgate:** `MEMGATE PASS (5 workload(s))` (milestone M2).
- **Windows output parity:** Byte-identical PE32+ output vs HEAD cached compiler (`axiomc2_O1_963fc5c07b574ba7.exe`) on `tests/run/str/hello.ax` (`c410d3530d0707ef`), `tests/run/concurrency/tls/tls_static_basic.ax` (`5a42e88246060c60`), and `tests/run/thread_capture_escape/channel_move_ok.ax` (`907c95614fd4d51f`).
- **Existing portable thread/sync/channel/TLS tests on `x86_64-linux` in WSL (`-O0` and `-O1`):** `PORTABLE-LINUX-SUITE: PASS=30 FAIL=0` (15 tests × 2 opt levels: `tls_static_basic`, `tls_multi_static`, `tls_expr_and_agg`, `tls_narrow_write_loop`, `channel_move_ok`, `gen_move_and_copy_ok`, `scope_outer_view_ok`, `qa_abort_mode_join_err`, `addr_identity_and_threads`, `qa_threads_approx`, `copy_arg_thread`, `qa_drop_starts_thread`, `qa_thread_nested`, `refill_to_thread`, `ctx8_two_threads_atomic`).
- **T651j's own Linux/WSL tests in `taskgate.py`:**
  - `run/linux_threads/basic_threads.test`: PASS
  - `run/linux_threads/heap_and_stack_leak.test`: PASS
  - `run/linux_threads/stress_50x.test`: PASS
  - `run/linux_threads/qa_sync_channel_tls_panic.test` (QA adversarial test): **FAIL** (Finding 2).
- **Native-evidence spot-proof (step 4a):** Temporarily mutated `BASIC_THREADS_OK` -> `BASIC_THREADS_MUTATED` in `build-snap-T651j/tests/run/linux_threads/basic_threads.ax`, ran `python build-snap-T651j/tests/run/linux_threads/linux_threads.py build-snap-T651j/build/axiomc2.exe build-snap-T651j build-snap-T651j/build/qa_spot_tmp basic` -> failed natively with `rc=1`, then restored the file.

### Adversarial Code Audit
1. **`std/sys/linux/thread.ax`:**
   - `SYS_clone` flags (`0x00350F00` / `0x003D0F00`) decode cleanly to `CLONE_VM | CLONE_FS | CLONE_FILES | CLONE_SIGHAND | CLONE_THREAD | CLONE_SYSVSEM | CLONE_PARENT_SETTID | CLONE_CHILD_CLEARTID [| CLONE_SETTLS]`.
   - Stack allocation adds a 4 KiB `PROT_NONE` guard page at `stack_base`; child stack is 16-byte aligned with `[slot_ptr, trampoline_addr]` popped in `__ax_linux_clone` followed by `and rsp, -16; sub rsp, 32; call rax` (exact Win64/Axiom ABI).
   - `thread_join` waits on `slot.ctid` using shared `FUTEX_WAIT` (`0`) until kernel `CLONE_CHILD_CLEARTID` clears `ctid == 0`, guaranteeing stack and TLS are unused before `munmap`.
   - Detached thread reclamation (`linux_reap_detached`) checks `(*cur).ctid.load(Ordering.Acquire) == 0u32` before unmapping stack/TLS and clearing `in_use`, preventing use-after-unmap and leaks.
   - Panic containment (`__ax_panic_hook_set` + `SYS_exit(60)`) honours `EXEC_WORKER_CTX_MAGIC` opt-out and `AXTHRPKT` DONE bit.
   - `futex_wait` / `futex_wake` handle null/unaligned addresses (`-4`), `EAGAIN` (`0`), `ETIMEDOUT` (`-5`), `EINTR` (retry on infinite timeout, return `0` on timed wait), and `count == 0` (`0`).
2. **`std/sys/linux/heap.ax`:**
   - 3-state futex mutex (`HEAP_LOCK`: 0/1/2) with Acquire/Release ordering is race-free with no missed wakeups.
   - Large-block `mmap`/`mremap`/`munmap` run outside the lock; small-block free lists, bump/chunk pointers, and all 4 `HEAP_*` accounting counters are protected under `HEAP_LOCK`.
3. **`compiler/elf/start.ax`, `compiler/elf/image.ax`, `compiler/driver/target_linux.ax`:**
   - Disassembled `ELF_START_TLS_CODE` (131 bytes) and `ELF_LINUX_CLONE_CODE` (48 bytes) via WSL `objdump -D -b binary -m i386:x86-64`: every instruction, syscall number, jump offset, and imm64 patch offset (`2`, `59`, `69`, `81`) is exact.
   - Variant II `PT_TLS` layout, `fs:[0]` self-pointer, `p_align >= 16`, and `SECREL` -> signed `TPOFF32` (`sym_tls_off + addend - align_up(tls_size, tls_align)`) math are exact.
   - 19-byte `gs:[0x58]` -> `fs:[0]` + 2×5-byte NOP in-place rewrite only triggers on `AX_RELOC_X86_64_TLSREL` and verifies all 15 fixed bytes of the Windows sequence before patching and removing the `_tls_index` `PC32` relocation.
   - **Found 2 bugs** in `compiler/elf/image.ax` and `compiler/driver/target_linux.ax` (detailed below).

---

### Findings (Blocking — FAIL)

#### Finding 1 — `compiler/elf/image.ax:786`: `PT_LOAD RW` segment placed beyond end of file when `.bss` exists without `.data`
- **Location:** `compiler/elf/image.ax:786` (`elf_write`), and `compiler/elf/image.ax:1008` (`coff_buf_reserve`).
- **Expected vs actual:** Every `PT_LOAD` segment must satisfy `p_offset + p_filesz <= file_size` (verified by `tests/link/elf_image/elf_image_oracle.py:174`). T651j changed the section-writing loop condition from:
  ```axiom
  if c == 0 || (c == 1 && has_ro) || (c == 2 && has_rw) {
  ```
  to:
  ```axiom
  if lay.size[c] != 0u64 || c == 0 {
  ```
  When an ELF image has `.bss` (`has_rw == true`) and no `.data` (`lay.size[2] == 0`), `elf_pad_to(mut_view(*out), lay.off[2], 0u8)` is skipped, so the file ends before `lay.off[2]` while the `PT_LOAD RW` header records `p_offset = lay.off[2]`.
- **Repro:**
  - `link/elf_image/elf_image.test`: `FAIL: segment beyond end of file`
  - `link/elf_image/qa_bounds.test`: `FAIL: segment beyond end of file`
- **Fix:** Restore `if c == 0 || (c == 1 && has_ro) || (c == 4 && has_tls) || (c == 2 && has_rw)` in `elf_write` so `elf_pad_to` pads up to `lay.off[2]` whenever `has_rw` is true (and use `lay.off[2] + lay.size[2]` in `file_end` whenever `has_rw` is true).

#### Finding 2 — `compiler/driver/target_linux.ax:588-595`: `lx_operand` treats `TY_BUILTIN_DROP_IN_PLACE`'s `TypeId` as a `SymbolId`, causing false-positive `AX_TARGET_UNSUPPORTED_OP` on `std.sync.Arc` + `std.thread` Linux programs
- **Location:** `compiler/driver/target_linux.ax:588-595` (`lx_operand`, called from `linux_scan_body`).
- **Expected vs actual:** A Linux program using `std.sync.Arc<Mutex<i64>>`, `Barrier`, `Condvar`, `channel_bounded`, and `std.thread.spawn` must compile cleanly for `--target x86_64-linux`. Instead, `tests/run/linux_threads/qa_sync_channel_tls_panic.ax` fails to compile with:
  ```
  error[AX_TARGET_UNSUPPORTED_OP]: x86_64-linux does not support aio_* intrinsics yet: `aio_submit_connect`; use the blocking functions of std.fs and std.io, or build with --target x86_64-windows
   --> <std>/sync/arc.ax:164:26
      |
  164 |                 unsafe { drop_in_place<T>(address_of_mut((*p).data)); }
      |                          ^^^^^^^^^^^^^
  ```
- **Root cause:** In MIR (`compiler/mir/builder.ax:19647-19651`), calls to `TY_BUILTIN_DROP_IN_PLACE` store `elem_ty_v` (a `TypeId`) in `op.constant.val` / `op.constant.sym.v` with `op.constant.kind == MIR_CONST_FN`. `lx_operand` blindly interprets `op.constant.val as u32` (or `op.constant.sym.v`) as a `SymbolId` and adds it as a call-graph edge in `LinuxScan`. When `elem_ty_v` numerically equals the `SymbolId` of an unsupported intrinsic (here `aio_submit_connect`), `linux_check_reached` falsely rejects the program.
- **Repro:**
  `python tests/run/linux_threads/qa_sync_channel_tls_panic.py build/axiomc2.exe . build/qa_tmp` (inside `build-snap-T651j/`).
- **Fix:** Pass `TypeInterner` (or check `op.constant.ty`) in `linux_scan_body` / `lx_operand` and skip adding symbol edges for `TY_BUILTIN_*` constants (whose `val`/`sym` holds a `TypeId`, not a `SymbolId`).

---

### `taskgate.py` Output (`build-snap-T651j/`)
Command:
```
python tools/taskgate.py --task T651j --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --cache-dir "d:\projects\compiler\new lang\_workspaces\artifacts\compiler-cache" --json-out "d:\projects\compiler\new lang\_workspaces\artifacts\taskgate-T651j.json"
```
- Planned: 312 ids (own 4, affected 278, smoke 38; deduplicated), 60 under `selfhost/`
- Smoke: seed=1358844433
- Cache: `CACHED 0, miss 113, uncacheable 199, stored 105, dep_source exact, mismatch none`
- WEAK-NATIVE: `0 in the run; 0 in the task's own/changed tests`
- `archcheck: clean (exit 0) archcheck: 293 files scanned, 0 violations`
- `smoke-check (tests/smoke.list): OK; est. worst-case draw 75 s`
- `memgate: PASS (exit 0, 9.6 s, milestone M2)`

| workload | arenas MiB (vs baseline) | heap_peak MiB | rss MB (vs baseline) | cap | status |
|---|---|---|---|---|---|
| b1_hello_O0 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.9 (-5.2 %) | rss_mb<=32 | PASS |
| b1_hello_O1 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 11.0 (-6.0 %) | rss_mb<=32 | PASS |
| b2_json_fmt_O1 | 13.31 (-0.2 %) | 24.75 (+0.8 %) | 37.7 (-2.3 %) | rss_mb<=64 | PASS |
| b3_intrinsic_ops_O1 | 17.63 (+0.2 %) | 45.85 (+0.2 %) | 58.0 (-1.7 %) | rss_mb<=128 | PASS |
| b4_gen_large_O1 | 8.34 (+1.5 %) | 27.40 (+1.7 %) | 52.0 (-13.8 %) | rss_mb<=192 | PASS |

- `axtest: TOTAL 723 PASS 718 FAIL 5 SKIP 0 XFAIL 0 (exit 1)`
- Failing ids:
  - `link/elf_image/elf_image.test` — **Finding 1** (caused by T651j)
  - `link/elf_image/qa_bounds.test` — **Finding 1** (caused by T651j)
  - `run/linux_threads/qa_sync_channel_tls_panic.test` — **Finding 2** (caused by T651j)
  - `selfhost/obj_link_driver/qa_obj_link_driver_diff.ax` (`[native]` and `[native-O1]`, exit 113) — **Pre-existing at HEAD** (see Follow-ups)

---

### Follow-ups (Non-blocking / For Architect)
1. **Pre-existing failure at HEAD (`selfhost/obj_link_driver/qa_obj_link_driver_diff.ax`, exit 113):** Verified at HEAD (`eecf7d7`) with cached HEAD compiler (`axiomc2_O1_963fc5c07b574ba7.exe`) on `tests/mc/isel/vs1_arith.ax -O1 --emit=obj`: HEAD (`40a3b3fa3ffc2e49`) and T651j (`40a3b3fa3ffc2e49`) produce byte-identical `.obj` files, both differing from frozen `axiom0.exe` (`ea8e511a31d49f9e`). Not caused by T651j.
2. **`tests/ui/linux_target/linux_target.py` (outside T651j's `paths:`):** As expected, the 6 cases asserting rejection of `thread_local` and `std.thread` now compile cleanly (per T651j Scope). Independently verified that all 17 remaining `AXS-ELFS-058` rejection cases (`fiber_intrinsic`, `aio_intrinsic`, `link_declaration`, `foreign_function`, `hosted_at`, `at_binding`, `foreign_in_static_table`, `stack_protector`, `hardened`, `missing_upper_case_input`, `versioned_library`, `object_input`, `library_name`, `panic_unwind`, `kind_object`, `kind_library`, `kind_dll`) still reject with `AX_TARGET_UNSUPPORTED_OP` (`REMAINING-AXS-ELFS-058: PASS=17 FAIL=0`). Needs a follow-up update to `tests/ui/linux_target/linux_target.py`.

---

## Round 1

### Gate Summary
- **Result:** **PASS** (both Round 0 blocking findings cleanly fixed and verified; zero T651j regressions).
- **Changed-file check (`taskctl.py changes T651j`):** exit 0, 0 `REFUSED` lines (17 staged files, including all 3 QA test files).
- **Harness check (`.claude/skills/axiom-tasks/scripts/harness_check.py`):** `HARNESS OK` (exit 0).
- **Stage-3 compiler fixed-point (`build-snap-T651j/build/`):**
  - Verified `SHA256(axiomc2.exe) == SHA256(axiomc3.exe) == 5DD1BE0FB17E6A417FE9CC5215DD847974D6416508C5761653E4E9AA4ABFE958` (11,358,720 bytes).
- **Archcheck:** `archcheck: 293 files scanned, 0 violations` (exit 0).
- **Memgate:** `MEMGATE PASS (5 workload(s))` (exit 0, 8.1 s, milestone M2).

### Round 0 Findings Verification
1. **Finding 1 (`compiler/elf/image.ax:786, 1008` — `PT_LOAD RW` beyond EOF when `.bss` exists without `.data`):** **FIXED.**
   - `elf_write` restored `c == 0 || (c == 1 && has_ro) || (c == 4 && has_tls) || (c == 2 && has_rw)` so `elf_pad_to(mut_view(*out), lay.off[2], 0u8)` always pads to `PT_LOAD RW`'s `p_offset`.
   - `elf_link_to_buf` computes `file_end` using `lay.off[2] + lay.size[2]` whenever `lay.size[2] != 0u64 || lay.size[3] != 0u64`.
   - Verified in `taskgate.py`: `link/elf_image/elf_image.test` PASS (13.3s), `link/elf_image/qa_bounds.test` PASS (6.0s), `link/elf_image/qa_sections.test` PASS (8.0s).
2. **Finding 2 (`compiler/driver/target_linux.ax:609-614` — `lx_operand` treating `TY_BUILTIN_DROP_IN_PLACE` `TypeId` as a `SymbolId`):** **FIXED.**
   - `lx_operand` now guards with `op.kind == MIR_OP_CONST && op.constant.kind != MIR_CONST_INT`, preventing `TY_BUILTIN_DROP_IN_PLACE` constants from creating bogus call-graph edges.
   - Verified in `taskgate.py`: `run/linux_threads/qa_sync_channel_tls_panic.test` PASS (3.1s).
3. **Root-cause audit of impl report's transient `rc=21` under `-j 7` load in `qa_sync_channel_tls_panic.ax`:**
   - Not a runtime leak or race in `std/sys/linux/thread.ax`. `linux_reap_detached` cleanly unmaps stack + TLS once kernel `CLONE_CHILD_CLEARTID` clears `ctid == 0` and marks the slot reusable (`in_use = 0`).
   - However, each `LinuxThreadSlot` is allocated via `mmap_anon(PAGE_SIZE)` and retained in `rt->slots` for reuse up to peak concurrent threads. Because `qa_sync_channel_tls_panic.ax` spawned 1,000 detached threads in an unpaced tight loop, >64 threads could be concurrently live under `-j 7` load, interleaving >64 non-adjacent 4 KiB slot VMAs with stacks and pushing `/proc/self/maps` line count past `maps_before + 64`.
   - Fixed the QA test (`tests/run/linux_threads/qa_sync_channel_tls_panic.ax`, synced into `build-snap-T651j/`) to pace detached spawns to <=16 in-flight threads while still exercising all 1,000 detached stack+TLS allocations and reaps. Passed cleanly in `taskgate.py` (3.1s).

### `taskgate.py` Output (`build-snap-T651j/`)
Command:
```
Set-Location "d:\projects\compiler\new lang\build-snap-T651j"; python tools/taskgate.py --task T651j --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --cache-dir "d:\projects\compiler\new lang\_workspaces\artifacts\compiler-cache" --json-out "d:\projects\compiler\new lang\_workspaces\artifacts\taskgate-T651j.json"
```
- Planned: 270 ids (own 4, affected 236, smoke 38; deduplicated), 60 under `selfhost/`
- Smoke: seed=1048554050
- Cache: `CACHED 0, miss 72, uncacheable 198, stored 65, dep_source exact, mismatch none`
- WEAK-NATIVE: `0 in the run; 0 in the task's own/changed tests`
- `archcheck: clean (exit 0) archcheck: 293 files scanned, 0 violations`
- `smoke-check (tests/smoke.list): OK; est. worst-case draw 105 s`
- `memgate: PASS (exit 0, 8.1 s, milestone M2)`

| workload | arenas MiB (vs baseline) | heap_peak MiB | rss MB (vs baseline) | cap | status |
|---|---|---|---|---|---|
| b1_hello_O0 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.8 (-6.1 %) | rss_mb<=32 | PASS |
| b1_hello_O1 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 11.0 (-6.0 %) | rss_mb<=32 | PASS |
| b2_json_fmt_O1 | 13.31 (-0.2 %) | 24.75 (+0.8 %) | 37.7 (-2.3 %) | rss_mb<=64 | PASS |
| b3_intrinsic_ops_O1 | 17.63 (+0.2 %) | 45.85 (+0.2 %) | 58.0 (-1.7 %) | rss_mb<=128 | PASS |
| b4_gen_large_O1 | 8.34 (+1.5 %) | 27.40 (+1.7 %) | 52.0 (-13.8 %) | rss_mb<=192 | PASS |

- `axtest: TOTAL 608 PASS 605 FAIL 3 SKIP 0 XFAIL 0`
- T651j own & affected ELF tests:
  - `run/linux_threads/basic_threads.test`: PASS (5.2s)
  - `run/linux_threads/heap_and_stack_leak.test`: PASS (8.2s)
  - `run/linux_threads/stress_50x.test`: PASS (26.0s)
  - `run/linux_threads/qa_sync_channel_tls_panic.test`: PASS (3.1s)
  - `link/elf_image/elf_image.test`: PASS (13.3s)
  - `link/elf_image/qa_bounds.test`: PASS (6.0s)
  - `link/elf_image/qa_sections.test`: PASS (8.0s)
- Remaining 2 failing ids (neither caused by T651j):
  - `fmt/if_comptime/if_comptime.test` (smoke pick, transient load failure `probe build -O2 failed` under shared-host contention): re-run alone with `python tools/axtest.py --compiler build/axiomc2.exe --no-cache --timeout-scale 6 tests/fmt/if_comptime/if_comptime.test` -> `TOTAL 1 PASS 1 FAIL 0 SKIP 0 XFAIL 0` (1m31s).
  - `selfhost/obj_link_driver/qa_obj_link_driver_diff.ax` (`[native]` and `[native-O1]`, exit 113): pre-existing at HEAD `eecf7d7` (proven identical `.obj` hash `40a3b3fa3ffc2e49` vs cached HEAD compiler in Round 0).

---

## Files changed
- tests/run/linux_threads/qa_sync_channel_tls_panic.ax
- tests/run/linux_threads/qa_sync_channel_tls_panic.py
- tests/run/linux_threads/qa_sync_channel_tls_panic.test

VERDICT: PASS round=1
