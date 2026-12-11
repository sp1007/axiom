# Unblock T514h — Two-phase activation for temporary call-argument `mut_view`s (ADR-0061)

## Tóm tắt

T514h bị chặn ở bước tự biên dịch `axiomc` (seeded stage B) do 84 chỗ gọi trên 15 file trong `compiler/`
có cùng dạng tự nhiên `f(mut_view(*b), …, b.field …)` bị luật một-pha thuần túy của SPEC-11 AXS-CAP-011 từ
chối với `AX_CAP_CONFLICT_READ`. Kiến trúc sư chọn phương án **(a) kích hoạt hai pha (two-phase activation)**
cho `mut_view` tạm truyền trực tiếp làm đối số gọi hàm (ghi nhận tại `ADR-0061` và cập nhật vào
`SPEC-11 AXS-CAP-011`): một biến tạm vô danh (`MIR_LOCAL_TEMP`) khởi tạo bởi `MIR_RVALUE_REF` (`mut_view`,
không phải view trả về `CAP_VK_RETURNED`) chỉ dùng duy nhất một lần làm đối số trực tiếp của một lệnh gọi
`Call` (không sống sau lệnh gọi) sẽ ở trạng thái đặt chỗ (reserved) cho tới khi lệnh gọi thực thi. Trong pha
đặt chỗ, thao tác READ trực tiếp owner ở các đối số sau được phép; WRITE (`AX_CAP_CONFLICT_MUT`), MOVE/drop
(`AX_CAP_OUTLIVES_OWNER`), biến có tên (`let m = mut_view(a)`), view trả về (`CAP_VK_RETURNED`), và xung đột
tạo `view`/`mut_view` theo AXS-CAP-003 vẫn bị từ chối. T514h được mở chặn ngay mà không cần task sửa 84 chỗ
gọi, không chạm file của T514j/T514k; kỹ sư áp dụng lại patch đã lưu (`_workspaces/patches/T514h-own.patch`
+ `T514h-tests.tar`), bổ sung kiểm tra đặt chỗ hai pha cùng các test biên dương/âm và chạy lại fixed-point.

## Decision

- **Chosen option: (a) Two-phase activation for temporary call-argument `mut_view`s (`ADR-0061`, TYPE B).**
  - **Reservation eligibility**: `MIR_LOCAL_TEMP` initialized by `MIR_RVALUE_REF` (`MIR_BORROW_MUT`, not
    `CAP_VK_RETURNED`), with exactly one use in the MIR body (as a direct argument of a single `Call`
    terminator) and not live after that call.
  - **Allowed while reserved**: direct owner READs (`CAP_ACC_READ`) in later argument expressions of the same
    call (including across control flow inside those arguments and direct `Copy` arguments of the call itself).
  - **Still rejected**: direct owner WRITEs (`AX_CAP_CONFLICT_MUT`), MOVEs/drops (`AX_CAP_OUTLIVES_OWNER`),
    overlapping `view`/`mut_view` creations (AXS-CAP-003), named `let` bindings
    (`let m = mut_view(a); let y = a; f(m)` → `AX_CAP_CONFLICT_READ`), and returned-view temporaries
    (`g(first(mut_view(a)), a.x)` → `AX_CAP_CONFLICT_READ`).
- **Rejected options**:
  - **(b) Strict single-phase + fix task for 84 sites across 15 `compiler/` files**: zero memory-safety gain
    (none of the 84 sites aliases a mutation), forces noisy hoisting boilerplate across `compiler/` and future
    Axiom code, and collides with concurrent task T514j on `compiler/driver/pipeline.ax`.
  - **(c) General two-phase borrows for named locals**: weakens the predictable semantics of explicit
    `let m = mut_view(a)` bindings without need.
- **Board / spec updates**:
  - Created `spec/decisions/ADR-0061-two-phase-call-arg-mut-view.md` via `taskctl.py adr-next`.
  - Updated `spec/SPEC-11-capability.md` (`AXS-CAP-011` two-phase paragraph, test matrix rows, references).
  - Updated `spec/ROADMAP.md` change log.
  - Updated `_workspaces/tasks/todo/T514h-e13-3-owner-access-while-capability-live.md` (`spec:`, Scope,
    Acceptance with positive + negative two-phase boundary tests, Log) and ran `taskctl.py unblock T514h`.
- **Note on T514h report follow-up**: The pre-existing `own_cap_check` bug where named `view`/`mut_view`
  locals stay active past their last use / block end (reported in `_workspaces/reports/T514h-report.md`
  §Follow-ups) is left untouched in this unblock and should be triaged separately (or folded into T514o).

## Verification

- `python .claude/skills/axiom-tasks/scripts/taskctl.py unblock T514h` — PASS (`unblocked T514h`).
- `python .claude/skills/axiom-tasks/scripts/taskctl.py lint _workspaces/tasks/todo/T514h-e13-3-owner-access-while-capability-live.md` — PASS.
- `python .claude/skills/axiom-tasks/scripts/taskctl.py validate` — PASS (`OK (870 tasks)`).
- `python .claude/skills/axiom-tasks/scripts/harness_check.py` — PASS.

## Files changed

- spec/decisions/ADR-0061-two-phase-call-arg-mut-view.md
- spec/SPEC-11-capability.md
- spec/ROADMAP.md
- _workspaces/tasks/todo/T514h-e13-3-owner-access-while-capability-live.md
- _workspaces/reports/unblock-T514h.md
