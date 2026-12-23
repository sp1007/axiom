# Plan — Linux Ubuntu x86-64 first (REQ-OWNER-015, ADR-0068)

STATUS: done (planning only; no compiler, std, tool or test file was changed)

## Tóm tắt

Chủ dự án yêu cầu ưu tiên việc tạo file chạy trên Ubuntu và compiler chạy được trên Ubuntu. Kế hoạch mới (ADR-0068):

- **Trước đây chưa có gì cho Linux.** Trong `compiler/` và `std/` chưa có trình ghi ELF, chưa có lớp gọi hệ thống Linux. Bốn task Linux
  có sẵn phải chờ gate P13 dù không cần gì từ P13. Chưa có task nào cho compiler tự chạy trên Linux. Nay các task này không chờ P13 nữa.
- **Đã thử thật:** mã máy của axiomc hiện tại, ghép vài chục dòng khởi động, chạy đúng trong WSL Ubuntu (in tiếng Việt, tính toán,
  mã thoát 42). Vì vậy không phải sửa bộ sinh mã; chỉ thêm trình ghi ELF, lớp gọi hệ thống và nối vào driver.
- **Mốc 1 (T651b):** trên Windows, `axiomc build x.ax --target x86_64-linux` tạo file chạy được trên Ubuntu, dùng được std.
- **Mốc 2 (T651i):** clone repo trên Ubuntu, build compiler, chạy test, gate và board tại đó. Từ mốc này có thể chuyển hẳn sang Linux.
- **Thứ tự:** T066b và T651 → T651b (mốc 1) → T651f → T651g → T651h → T651i (mốc 2). Song song: T651e, T651c → T651a, T651d.
- **Chạy ngay được:** T066b, T651, T651c, T651d. T066c cũng sẵn sàng nhưng không nằm trên đường tới hai mốc.
- **Điểm chờ:** T651b phải đợi T528a, T558b (đang chạy) và T558a, vì các task này đang sửa cùng file driver.
- **Rủi ro chính:** (1) `compiler/driver/pipeline.ax` bị nhiều task cùng sửa, nên đoạn này chạy lần lượt; (2) lỗi chỉ lộ khi compiler tự biên dịch
  trên Linux (T651g); (3) nhiều test chỉ dành cho Windows, phải được liệt kê rõ là bỏ qua, không được ẩn lỗi.
- **Chưa có ở mốc 2:** thread và biến riêng theo thread (T651j), fiber và `@at` (T651k), gọi thư viện C (T066, T658, T659), async I/O (T941). Compiler
  không cần các phần này. Chương trình dùng đến sẽ bị báo lỗi rõ ràng, không chạy sai.
- **Việc của chủ dự án trên máy Ubuntu (sau T651h):** `sudo apt install git python3 python-is-python3 binutils`, clone repo, chạy
  `python tools/build_axiomc.py`; cài Claude Code nếu muốn agent làm việc tại đó. Không cần gcc hay cmake. Compiler đầu tiên là một file
  nén khoảng 1,4 MB trong repo, có kiểm tra mã băm. Hiện tại chưa phải làm gì.

## Findings

| Topic | Fact |
|---|---|
| Gate dependency | T066, T651, T652 depended on T313 only through the phase rule. Their inputs (`unsafe asm`, `static mut`, separate compilation) are done |
| Calling convention | The Win64 convention is fixed in `isel.ax`, `frame.ax`, `session.ax`. A static program without libc does not need SysV inside |
| Linker | `LinkerContext` (after loading objects) is reusable; only layout, headers and start code are PE-specific |
| Compiler host calls | Only `compiler/driver/pipeline.ax` calls kernel32 directly (memory report, `--low-memory` child). All else goes through `std.core.host` |
| axiom0 | Fixed table of host functions: in Stage 1 a new one is its default body. T651e and T651f state how to handle this |
| Inline asm | An unknown mnemonic emits nothing and reports nothing; `syscall` is unknown today (T651 adds it; T699c owns the general list) |
| Tools | `.exe` names and Win32 memory queries in `bootstrap.py`, `build_axiomc.py`, `axtest.py`, `memgate.py`, `taskgate.py`; about 200 test scripts mention `.exe` |
| WSL | Ubuntu 26.04, Python 3.14, git, binutils; no `python` command, no gcc; 7 GB RAM; 8 MiB default stack. `wsl.exe -- bash -c` lost `$?`; `--exec` works |
| Seed size | `build/axiomc.exe` 10,236,416 bytes; `xz -9e` 1,372,784 bytes |

Experiment files were kept outside the project. The experiment used the existing `build/axiomc.exe`, not a build of the current HEAD.

## Dependency graph

```
now ──┬─ T066b (ELF image) ───────────┐
      ├─ T651 (std.sys.linux) ─┬──────┼─ T651b (driver) = M1 ─┐
      │                        └─ T651e (host services) ──────┴─ T651f ─┐
      │   T528a, T558b (running) → T558a ┘(before T651b)               │
      ├─ T651c (test tools) ── T651a (build scripts) ──────────────────┴─ T651g ─ T651h ─┐
      │        └─────────────────────────────────────────────────────────────────────────┼─ T651i = M2 ─ T066a (CI)
      ├─ T651d (board scripts) ──────────────────────────────────────────────────────────┘
      └─ T066c (.o/.a, later) ── T066 (C boundary, after T651b) ─┐
           T651b ── T651j (threads) ── T651k (fibers, @at) ──────┴─ T652 (conformance, also after T651i)
```

With four slots: T066b and T651 first (T528a and T558b use the other two), then T651c, T651d, T651e, T651a. T651b, T651f and T651g run one after another.

## Gates

- T313 (P13): unchanged; it has no Linux task.
- T316 (P16): still depends on T313; now lists T066a–T066c and T651a–T651k. It stays PASS or BLOCKED.
- T654, T658, T659, T663, T679, T683 and the other P16 epics keep T313. No real reason was found to move libc linking or AArch64.

## Priorities

12: T066b, T651, T651e, T651b, T651f, T651g. 13: T651c, T651a, T651h, T651i. 14: T651d. The unsound-code tasks at 10 and 11 (T528b, T558a, T588–T591)
stay ahead. T591 (11) also edits `pipeline.ax` and may run before T651b.

## Checks

`taskctl.py lint` (17 files), `taskctl.py validate` (952 tasks), `harness_check.py`, `reqcov.py --strict`: OK.

## Files changed

- spec/decisions/ADR-0068-linux-host-first.md
- spec/SPEC-80-linux-x86-64-elf-static.md
- spec/ROADMAP.md
- spec/INDEX.md
- spec/diagnostics.md
- spec/invariants.md
- spec/requirements/OWNER.md
- spec/requirements/CATALOG.md
- _workspaces/tasks/todo/T066-linux-x86-64-sysv-abi-elf64-writer-static-elf-link.md
- _workspaces/tasks/todo/T066a-ci-linux-x86-64-hosted-job.md
- _workspaces/tasks/todo/T316-phase-p16-gate-targets-platforms.md
- _workspaces/tasks/todo/T559a-e14-2-std-core-trait-impls-primitives.md
- _workspaces/tasks/todo/T651-e16-9-std-sys-linux-syscalls-wsl-runner.md
- _workspaces/tasks/todo/T652-e16-9-linux-x86-64-static-elf-conformance.md
- _workspaces/tasks/todo/T066b-e16-9-elf64-static-image-writer-start-stubs.md
- _workspaces/tasks/todo/T066c-e16-9-elf64-object-writer-reader-gnu-ar.md
- _workspaces/tasks/todo/T651-e16-9-std-sys-linux-syscalls-providers.md
- _workspaces/tasks/todo/T651a-e16-9-bootstrap-and-build-scripts-on-linux.md
- _workspaces/tasks/todo/T651b-e16-9-driver-wiring-target-x86-64-linux.md
- _workspaces/tasks/todo/T651c-e16-9-test-tools-on-linux-and-wsl-runner.md
- _workspaces/tasks/todo/T651d-e16-9-board-scripts-and-snapshots-on-linux.md
- _workspaces/tasks/todo/T651e-e16-9-host-services-intrinsics-both-systems.md
- _workspaces/tasks/todo/T651f-e16-9-compiler-without-kernel32-default-target-host.md
- _workspaces/tasks/todo/T651g-e16-9-linux-self-hosting-fixed-point-cross-host-identity.md
- _workspaces/tasks/todo/T651h-e16-9-compiler-seed-in-repo-and-ubuntu-setup.md
- _workspaces/tasks/todo/T651i-e16-9-test-suite-and-task-gate-on-ubuntu.md
- _workspaces/tasks/todo/T651j-e16-9-linux-threads-futex-thread-local.md
- _workspaces/tasks/todo/T651k-e16-9-linux-fibers-and-hosted-at-mapping.md
- _workspaces/reports/plan-linux-host-1223.md
