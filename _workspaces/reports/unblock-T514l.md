# Unblock T514l — `tests/run/closure/qa_mixed_captures.ax` violates AXS-CAP-010/011

## Tóm tắt
T514l bị block ở vòng QA 0 (F1) do test hiện có `tests/run/closure/qa_mixed_captures.ax:20:8` bị từ chối hợp lệ với lỗi `AX_CAP_CONFLICT_READ`. Trong test đó, closure `c` capture đồng thời `(view(a), mut_view(b), view(s))`, gọi `c(5)` lần 1, đọc trực tiếp `b` ở dòng 20 (`if b != 25`), rồi gọi `c(5)` lần 2. Trước T514l, aggregate nhiều view chỉ giữ capability cuối cùng (`view(s)`) nên vô tình làm rơi `mut_view(b)`. Khi T514l đóng lỗ hổng soundness theo SPEC-11 AXS-CAP-010/011 (ADR-0059 A3 + D3), việc từ chối dòng 20 là hoàn toàn đúng đặc tả; tuy nhiên file test nằm ngoài `paths:` của T514l. Quyết định: cấp quyền sở hữu `tests/run/closure/qa_mixed_captures.ax` vào `paths:` của T514l và bổ sung mục Scope/Acceptance yêu cầu kỹ sư cập nhật test để chỉ kiểm tra `b` sau lần gọi cuối cùng của `c` (giữ nguyên các kiểm tra mixed-capture còn lại, tuyệt đối không nới lỏng rule capability), sau đó unblock T514l để sửa atomic trong cùng commit.

## Decision

### Classification
TYPE A (test update to match existing canonical rule SPEC-11 AXS-CAP-010/011 and ADR-0059 A3 + D3; no spec change or ADR needed).

### Options considered
1. **Grant `tests/run/closure/qa_mixed_captures.ax` in T514l `paths:` and add explicit Scope/Acceptance item (Chosen).**
   - Keeps the test adjustment atomic with the compiler fix in T514l so HEAD and post-T514l both remain green without touching `baseline-failures.txt` or creating a 1-line prerequisite task.
   - Preserves all mixed-capture coverage (`view(a)`, `mut_view(b)` mutation across two calls, `view(s)`, `r1 == 65`, `r2 == 70`, and post-last-use `b == 30`) while removing only the illegal intermediate direct read `if b != 25 { return 2; }` while `c`'s `mut_view(b)` is still live.
2. **Edit `tests/run/closure/qa_mixed_captures.ax` directly in the architect unblock commit.**
   - Rejected: splits the test update from the compiler change that triggers it, and architect normally scopes/owns task & spec changes while the implementing engineer + QA own test edits and verification.
3. **File a separate prerequisite task for `qa_mixed_captures.ax`.**
   - Rejected: unnecessary overhead for a 1-line test fix directly caused by T514l's soundness fix.
4. **Weaken capability checking or add `qa_mixed_captures.ax` to `_workspaces/baseline-failures.txt`.**
   - Rejected: `AX_CAP_CONFLICT_READ` at line 20 is required by SPEC-11 AXS-CAP-010/011 (ADR-0059 A3 + D3).

### Actions taken
- Updated `_workspaces/tasks/todo/T514l-e13-3-cap-projected-destination-multi-view-aggregates.md`:
  - Added `tests/run/closure/qa_mixed_captures.ax` to `paths:`.
  - Added Scope and Acceptance items instructing T514l to remove the intermediate direct read of `b` between the two calls to `c` while keeping `r1 == 65`, `r2 == 70`, and the post-last-use `b == 30` check intact (and never weakening the capability rule).
  - Added `tests/run/closure` to the no-regression acceptance list.
- Unblocked T514l via `python .claude/skills/axiom-tasks/scripts/taskctl.py unblock T514l`.
- Verified `taskctl.py lint`, `taskctl.py validate`, and `harness_check.py`.

## Files changed
- _workspaces/tasks/todo/T514l-e13-3-cap-projected-destination-multi-view-aggregates.md
- _workspaces/reports/unblock-T514l.md
