# Axiom trên Codex

Đọc cùng [CLAUDE.md](CLAUDE.md) và [AGENTS.md](AGENTS.md). Dùng quy tắc dưới đây cho việc chọn model và điều phối trên Codex. Giữ các quy tắc chung của dự án. Lệnh swarm và mã model Antigravity chỉ áp dụng trong Antigravity.

## Chọn model theo công việc

Coordinator giữ model của phiên hiện tại. Chọn model cho từng agent theo trường `model` khi triển khai hoặc sửa lỗi và `gate_model` khi QA. Giữ nguyên metadata trên board.

| Mức | Model Codex | reasoning_effort | Công việc |
| --- | --- | --- | --- |
| 1 | `gpt-6-luna` | `medium` | Chạy fullrun, rebase, re-gate, harness Python đơn giản, test conformance/UI, stdlib cục bộ, QA nhẹ có oracle rõ ràng. |
| 2 | `gpt-6.2-sol` | `high` | Parser, resolve, typeck, MIR, verifier, optimizer, LIR, x64, async lowering, QA vòng 0 của compiler lõi và phân tích regression. |
| 3 | `gpt-6.3-astra` | `high` | Thiết kế SPEC/ADR, duyệt phase, QA bảo mật, lỗi khó xác định nguyên nhân, thay đổi nền tảng hoặc lỗi âm thầm liên quan đến ownership, drop, trait hay state machine. |

- Mặc định ánh xạ `sonnet` sang mức 1 và `opus` sang mức 2. Chọn mức cao hơn khi phạm vi trong bảng đòi hỏi. Nếu thiếu metadata và chưa rõ độ khó, dùng mức 2.
- Sau QA FAIL do lỗi kỹ thuật, nâng một mức cho lượt sửa, tối đa mức 3. Lượt sửa thứ hai hoặc task bị park do lỗi kỹ thuật dùng mức 3. Dùng `xhigh` khi cần phân tích nhiều tầng compiler hoặc giải quyết mâu thuẫn đặc tả.
- Tách việc chạy kiểm thử khỏi duyệt kết quả. Chạy suite của phase ở mức 1 và duyệt phase ở mức 3.

## Điều phối

1. Khi xây, sửa hoặc kiểm thử compiler, đọc `.claude/skills/axiom-compiler/SKILL.md` và hướng dẫn liên quan trong `.claude/skills/`. Tra board ở `_workspaces/tasks/`. Trả lời trực tiếp câu hỏi đơn giản.
2. Kiểm tra model và mức suy luận có sẵn bằng `list_agent_models`. Khi chỉ định model riêng qua `spawn_agent`, đặt `fork_turns="none"`. Gửi đường dẫn quy tắc, mã task, vai trò, phạm vi được sửa, tiêu chí đạt và bằng chứng cần trả về. Khi kế thừa toàn bộ hội thoại, giữ model của phiên cha.
3. Đặt tên theo mẫu `t436_impl`, `t436_qa`, `t436_fix`. Thêm hậu tố vòng nếu cần tên mới. Giao QA cho agent độc lập. Đặt `max_parallel = 4` cho tối đa 4 subagent, không tính coordinator. Chỉ dùng số slot worker thực tế còn trống của phiên. Kiểm tra `paths` và `locks` trước khi giao. Task critical chạy một mình.
4. Khi model không khả dụng, chọn model cùng mức hoặc cao hơn nếu có. Nếu cần đổi model, lưu tiến độ, kết quả test và phần còn lại rồi bàn giao cho agent mới sau khi agent cũ dừng ghi. Không giả định có thể đổi model tại chỗ hoặc đọc quota còn lại. Với lỗi hạ tầng hay 429, giữ nguyên số lượt thử và áp dụng lịch lùi 30/60/120 phút theo harness. Báo rõ nếu phiên không thể tự tiếp tục.

## Kiểm định và đóng task

- **Impl và fix** — Khi sửa `compiler/`, chạy `build_axiomc.py --stage 3`. Chạy `axtest.py` theo phạm vi và `--smoke`, `tools/archcheck.py`, `taskctl.py changes <ID>` và `harness_check.py`. Không chạy full `taskgate.py` trong working tree chung.
- **QA** — Tạo snapshot sạch bằng harness. Chỉ build và test trong `build-snap-<ID>/`. Chạy đầy đủ `taskgate.py` một lần cho mỗi vòng QA trên snapshot đó với `--cache-dir`. Nếu phải kiểm định lại sau thay đổi, tạo snapshot mới. Giữ lịch fullrun riêng của dự án.
- **Kết thúc** — Ghi bằng chứng PASS hoặc FAIL, nêu rõ kiểm tra chưa chạy. Chỉ đóng task bằng `taskctl accept`. Coordinator push thường theo quy trình dự án và kiểm tra CI sau push và mỗi tick. Xử lý CI đỏ trước task mới.

Giữ T224 ở trạng thái deferred. Không sửa hoặc stage `docs/`, không viết lại lịch sử remote, không commit bundle tự sinh. Subagent không sửa `.claude/settings.json`. Giữ quy ước ngôn ngữ và yêu cầu trong `spec/requirements/OWNER.md` theo CLAUDE.md.
