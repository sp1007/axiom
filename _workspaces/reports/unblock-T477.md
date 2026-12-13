# Unblock Report — T477 (E12.5 — Runtime CPU feature detection (CPUID/XGETBV) in std.arch & oracle feature simulation)

## Tóm tắt
- **Nguyên nhân bị chặn**: `T477` đạt toàn bộ các bài kiểm tra tính năng (`std/arch_detect`, `bundles_current.test`, `selfhost/*`, `archcheck`, `SPEC-44 §3` audit và các bài kiểm tra adversarial của QA), nhưng thất bại ở vòng QA 0 (`_workspaces/reports/T477-qa.md`) đúng 1 bài kiểm tra: `encode/encode_tables_current.test`.
- **Chi tiết kỹ thuật**: Khi `T477` bổ sung `CPUID` và `XGETBV` vào `compiler/target/x64/encode.ax`, tệp được quản lý bởi Git `tests/encode/axiom/gnu_as_vectors.ax` (nhúng nguyên văn `compiler/target/x64/encode.ax` và được kiểm tra bởi `tools/gen_encode_tests.py check`) bị lỗi thời. Do `tests/encode/axiom/gnu_as_vectors.ax` chưa nằm trong `paths:`/`locks:` của `T477`, kỹ sư không thể tự tái tạo tệp này.
- **Kiểm tra `tools/gen_encode_tests.py`**: Script ghi 2 tệp: `tests/encode/encode_tests.inc` (chỉ thay đổi khi danh sách vector `build_vectors()` hoặc đầu ra GNU `as` thay đổi) và `tests/encode/axiom/gnu_as_vectors.ax` (nhúng nguyên văn `compiler/target/x64/encode.ax`). Lịch sử các commit gần nhất sửa `encode.ax` (`T513`, `T471`, `T508`, `T534`, `T480`) xác nhận chỉ `tests/encode/axiom/gnu_as_vectors.ax` thay đổi khi thêm encoder mới vào `encode.ax`.
- **Quyết định**: Bổ sung `tests/encode/axiom/gnu_as_vectors.ax` vào `locks:` của `T477`, ghi rõ yêu cầu chạy `python tools/gen_encode_tests.py` và kiểm tra `encode/encode_tables_current.test` trong `## Scope` và `## Acceptance`, sau đó mở khóa `T477` (`taskctl.py unblock T477`).

## Decision, Options & Rationale

### Classification
- **TYPE A — Task-file lock / scope omission** (no spec or architecture change required).

### Options Considered
1. **Option A — Add `tests/encode/axiom/gnu_as_vectors.ax` to `T477`'s `locks:`, document regeneration in Scope/Acceptance, and unblock `T477` (Chosen).**
   - *Accepted*: `tests/encode/axiom/gnu_as_vectors.ax` is a shared generated file modified by every task that edits `compiler/target/x64/encode.ax` (e.g., `T480`, `T534`, `T508`, `T471`, `T513`). Putting it in `locks:` (not `paths:`) properly serializes concurrent `encode.ax` edits without claiming exclusive ownership. No other active task in `_workspaces/tasks/doing/` locks this file. `tools/gen_encode_tests.py` also writes `tests/encode/encode_tests.inc`, whose content only depends on `build_vectors()` and GNU `as` and remains unchanged when only `encode.ax` is edited.
2. **Option B — Create a separate follow-up task to regenerate `tests/encode/axiom/gnu_as_vectors.ax`.**
   - *Rejected*: Violates the invariant that every committed task passes `encode/encode_tables_current.test` and keeps the repo green at every commit.

### Applied Changes
1. Updated `_workspaces/tasks/todo/T477-e12-5-std-arch-cpuid-xgetbv-runtime-detect.md`:
   - Added `tests/encode/axiom/gnu_as_vectors.ax` to `locks:`.
   - Added a `## Scope` note to regenerate `tests/encode/axiom/gnu_as_vectors.ax` via `python tools/gen_encode_tests.py` after editing `compiler/target/x64/encode.ax`.
   - Added an `## Acceptance` item verifying `encode/encode_tables_current.test` passes after regeneration.
2. Ran `python .claude/skills/axiom-tasks/scripts/taskctl.py unblock T477` (status reset to `todo`).
3. Verified `taskctl.py lint`, `taskctl.py validate`, and `harness_check.py`.

## Files changed
- _workspaces/reports/unblock-T477.md
- _workspaces/tasks/todo/T477-e12-5-std-arch-cpuid-xgetbv-runtime-detect.md
