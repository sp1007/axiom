# ADR-0068 — Linux x86-64 moves ahead of the P13 gate: Linux programs, then a Linux-hosted compiler

Status: accepted (2026-12-23, architect; owner-delegated decision). D1, D5, D6, D7: Type B. D2, D3, D4: Type C for SPEC-80
(no released program is affected: nothing emits ELF yet).
Revisit: yes — D2 (speed of the shared register convention, measured in T652) and D5 (a binary seed in the repository).

## Tóm tắt

Chủ dự án yêu cầu (2026-12-23, REQ-OWNER-015): ưu tiên tạo file chạy trên Ubuntu và compiler chạy được trên Ubuntu để
chuyển việc phát triển sang Linux. Các quyết định:
- **D1 — Bỏ chờ gate P13.** Task Linux không dùng gì của P13 chưa xong, nên không còn phụ thuộc T313. T316 vẫn là gate của P16.
- **D2 — Hàm Axiom gọi nhau trên Linux bằng đúng quy ước thanh ghi như trên Windows.** Chương trình tĩnh không dùng libc nên nhân
  Linux không quan tâm quy ước nội bộ. Nhờ vậy không phải sửa bộ sinh mã trước. Quy ước SysV chỉ cần khi gọi thư viện C (T066).
  Đã thử thật: mã máy do axiomc hiện tại sinh ra, ghép vài chục dòng khởi động, chạy đúng trên Ubuntu.
- **D3 — Trình ghi ELF nằm ở `compiler/elf/`**, dùng lại phần nạp object của trình liên kết hiện có, viết được ngay.
- **D4 — Khởi động, ngăn xếp, bộ nhớ:** cách Linux cho kết quả giống Windows (ngăn xếp theo `--stack-reserve`, bộ nhớ cấp phát
  được xoá về 0). Tính năng chưa có trên Linux bị báo lỗi rõ ràng.
- **D5 — Compiler đầu tiên trên máy Ubuntu mới:** một file nén khoảng 1,4 MB nằm trong repo, kèm mã băm và cách tạo lại trên Windows.
  Không cần cài gcc hay tải thêm gì.
- **D6 — Không ghi `--target` thì tạo file cho hệ điều hành đang dùng.** Lệnh giống nhau trên Windows và Linux.
- **D7 — Công cụ và quy trình:** cùng script Python chạy trên cả hai hệ điều hành.

## Context

- Nothing for ELF, SysV or Linux exists in `compiler/` or `std/`. T066, T651 and T652 waited for the P13 gate T313 (about
  20 open tasks) by the phase rule only. None of their technical inputs is an open P13 task: `unsafe asm` (T534), `static mut`,
  `--profile`, and separate compilation are done.
- No task on the board made `axiomc` itself run on Linux, ported the tools, or provided a first compiler there.
- `axiom0` emits PE only and is frozen (REQ-OWNER-004, ROADMAP R3/R7).
- `compiler/driver/pipeline.ax` calls kernel32 directly for memory statistics and for the `--low-memory` child process.
- All code generation assumes the Win64 register convention in many places (`isel.ax`, `frame.ax`, `session.ax`, 6 `abi_win64()` calls).
- **Experiment (2026-12-23).** A program with string output, a 7-argument call, checked arithmetic and a 16 KiB array was
  compiled by today's `axiomc.exe build --emit=obj`. The object was converted to ELF (`objcopy -I pe-x86-64 -O elf64-x86-64`,
  then addends of `R_X86_64_PC32` corrected by -4, which `objcopy` loses) and linked by `ld` in WSL Ubuntu with about 60 lines of
  assembly: `_start` (64 MiB `mmap` stack, call of `ax_main`), `__ax_host_print`, `__ax_host_print_int`, `axiom_panic`. It printed the
  right UTF-8 bytes and numbers and returned exit code 42.

## Options and decisions

### D1 — order
1. Keep T313 before P16. Rejected: weeks of delay with no technical reason.
2. Move the whole of P16. Rejected: the other targets do depend on P13 results and are not requested.
3. **Epic E16.9 leaves the P13 phase dependency (chosen).** Its tasks depend only on the tasks whose files or features they use.
   T316 keeps T313 in its `depends` and lists every task of E16.9, so the P16 gate is as strict as before. T313 does not list
   Linux tasks and is not affected. T654, T658, T659, T663, T679, T683 and all other P16 epics keep T313.
   Dynamic libc linking and AArch64 do not move.

### D2 — register convention (amends SPEC-80 AXS-ELFS-006, -017, -020)
1. SysV for all Axiom functions first. Rejected: touches instruction selection, frames and register allocation in many places,
   errors are silent, and it blocks both milestones.
2. Win64 now and SysV for everything later. Rejected: converts and re-verifies the whole back end twice for a small gain.
3. **One Axiom convention on every x86-64 system (the current one); SysV only at the C boundary (chosen).** `extern "C"` and
   `extern "system"` functions use SysV on Linux (T066). The Axiom convention is not a public ABI (AXS-UNS rules promise only
   `extern`), so programs cannot observe it. Benefit: the machine code of a function is the same for both systems, and Linux
   inherits every existing back-end test. Until T066 is done, linking a foreign object, `.a` or `@link` on Linux is an error,
   never a call with the wrong registers.

### D3 — where the ELF writer lives (amends the paths in SPEC-80)
1. `compiler/obj/elf` and `compiler/link/elf`. Rejected: running and waiting tasks own these directories.
2. **`compiler/elf/` (chosen):** `image.ax` + `start.ax` (T066b), `object.ax` + `archive.ax` (T066c). The image writer takes the
   existing `LinkerContext` after the objects are loaded. So single-object, multi-module and `--low-memory` builds, symbol
   resolution and section garbage collection work without a second implementation; only layout, headers, relocation application
   and start code are new. Between the compiler's own stages the unit format stays COFF; it is internal.

### D4 — hosted start, memory and missing features (amends AXS-ELFS-033, -042; adds AXS-ELFS-054..058)
- `_start` maps a stack of the `--stack-reserve` size with a guard page and switches to it. The 8 MiB default of Linux would make
  the compiler (64 MiB reserve) crash, and the limit would depend on the user's shell.
- `_start` stores the initial stack pointer in one `static mut` of `std.sys.linux.process` when that symbol is linked. This needs no
  foreign symbol and no second global table.
- `heap_alloc` and the grown part of `heap_realloc` return zeroed memory, as the Windows provider does; programs and the
  compiler would otherwise behave differently between systems.
- `thread_local`, `std.thread`, fibers, `aio_*`, hosted `@at` mapping, `--panic unwind`, and foreign inputs are rejected with
  `AX_TARGET_UNSUPPORTED_OP` until their tasks (T651j, T651k, T941, T709, T066) deliver them.

### D5 — the first compiler on a clean Ubuntu machine
1. Extend axiom0 to emit ELF. Rejected: forbidden (REQ-OWNER-004).
2. A release asset only. Rejected as the main way: needs a public tag and a network step, and a clone alone cannot be built.
3. Copy a cross-built file from Windows by hand. Kept as the fallback; needs a Windows machine for every new clone.
4. **A compressed seed in the repository (chosen):** `bootstrap/seed/axiomc-x86_64-linux.xz` plus `bootstrap/seed/seed.json` (source
   commit, SHA-256 of the unpacked file, build command). Measured size with `xz -9e`: 1.4 MB for today's 10.2 MB compiler. The compiler source
   stays within the axiom0 subset, so an old seed keeps compiling new source; the seed changes only when that stops being
   true or a seed bug is found, never per task. Zig ships its bootstrap the same way.
   Trust: the tool checks the hash; the seed is used only to build A, and A builds B, and B builds C; B and C must be identical; on Windows
   `python tools/build_axiomc.py --verify-seed` rebuilds the seed from the recorded commit through axiom0 and compares hashes.

### D6 — default target (adds AXS-ELFS-059)
1. Windows everywhere unless `--target` is given. Rejected: on Linux every command would need an option (REQ-OWNER-014).
2. **The host system (chosen).** `axiomc build x.ax` on Ubuntu writes `x`, on Windows `x.exe`. `x86_64-windows` and `x86_64-linux` are accepted as
   short names beside the existing triple. Two builds with the same explicit target are byte-identical on both hosts.

### D7 — tools and tests
- The tools stay the same Python scripts. A small shared module `tools/hostenv.py` holds what differs (executable suffix, memory
  peak of a child, running a Linux program from Windows through `wsl.exe --exec`). Tests that check Windows-only features are listed in one
  data file and shown as skipped on Linux, not deleted or edited one by one.
- `wsl.exe -- bash -c "..."` expands `$` a second time (`$?` was lost in the experiment): the runner must use `wsl.exe --exec`.
- Development on Ubuntu needs `git`, `python3` and `python-is-python3` (tests call `python`). `binutils` is needed for tests that compare
  with GNU tools. No C compiler is needed.

## Consequences

- New and changed tasks: T066, T066a, T066b, T066c, T651, T651a–T651k, T652; T316 lists all of them. T559a `paths` are narrowed to the files it
  changes, so that `std/core/host.ax` is free.
- Milestone M1 (Linux programs from Windows) = T651b. Milestone M2 (develop on Ubuntu) = T651i.
- SPEC-80 is amended in place; rule ids are kept. SPEC-20's bootstrap chain on Windows does not change.
- Affected later: T709 adds ELF unwinding, T654 records "Axiom convention" and "C convention" as separate fields of `TargetDesc`.

## Sources

Owner 2026-12-23 (REQ-OWNER-015); REQ-OWNER-004, -010, -012, -014; ROADMAP R6, R7, R9; SPEC-80; SPEC-04 AXS-EXT-052, -110; ADR-0002;
ADR-0054; ADR-0064; 0192; 0181.
