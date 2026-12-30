Xem CLAUDE.md

Khi chạy trong Codex, đọc thêm [CODEX.md](CODEX.md) để chọn model và điều phối agent.

## Quy tắc bắt buộc cho Muse

Muse viết code, Claude là người gác cổng: chỉ Claude (hoặc chủ dự án) nhập code vào `main`. Quy trình đầy đủ: CLAUDE.md, mục "Người gác cổng".

1. **Chỉ làm trên nhánh `muse`.** Không commit, push hay merge vào `main`. Đầu mỗi đợt, khi đợt trước đã được nhập: `git fetch origin`, `git switch muse` (lần đầu: `git switch -c muse origin/main`), `git merge --ff-only origin/main`, rồi `git push -u origin muse`.
2. **Mỗi đợt 3–5 task cùng chủ đề.** Push sau mỗi `accept`: CI chạy cả Windows lẫn Linux trên nhánh `muse`. Không cần pull request.
3. **CI đỏ thì dừng nhận task mới và sửa trước.** `taskctl accept` từ chối khi CI đỏ; không đặt `ci_fix: true` cho task không phải để sửa CI.
4. **Không để code dở lọt vào commit.** Code của task chỉ vào lịch sử qua `taskctl accept`. Cấm `git add -A`, `git add .`, `git commit -a`, `--no-verify`. Commit mở task (`arch: …`) chỉ có file trong `_workspaces/`, `spec/`, `.claude/`.
5. **Sửa `compiler/` hoặc `std/`:** chạy `python3 tools/axiom0_parse_check.py --root build-snap-<ID>` trước khi báo xong (cần `clang` hoặc `gcc`).
6. **Ghi rõ phần chưa kiểm được.** Test bị bỏ qua trên Linux không phải là PASS. Test cũ bị sửa, mục mới trong `tests/windows-only.list`, golden, baseline hay ngưỡng bị đổi: liệt kê từng cái kèm lý do trong báo cáo của task.
7. **Không tự đóng gate phase (T3NN).**
8. **Hết đợt thì tự bàn giao rồi tự chờ, không cần chủ dự án.** `python3 .claude/skills/axiom-tasks/scripts/muse_batch.py ready <ID> <ID> …` (lệnh tự chờ CI của commit cuối; mã 1 = CI đỏ, sửa trước; mã 3 = chưa có kết quả, chạy lại), rồi `… muse_batch.py wait`:
   - mã 0: đã nhập vào `main` → làm quy tắc 1 rồi bắt đầu đợt mới;
   - mã 10: bị trả lại → đọc file duyệt được in ra, sửa hết trên cùng nhánh kèm test hồi quy, `ready` lại;
   - mã 3: chưa có kết quả → chạy `wait` lại. Trong lúc chờ không nhận task mới.
9. **Hook commit phải hoạt động.** `git config --show-origin core.hooksPath` phải ra `.githooks`. Nếu môi trường ép thành `/dev/null`, trước mỗi `git commit` tự kiểm danh sách file bằng `git diff --cached --name-only` theo quy tắc 4; Claude kiểm lại từng commit khi duyệt.

## Quy tắc chọn model khi chạy trong Antigravity

Do các model Gemini 4 dùng chung bể quota trong khi dự án đã có đặc tả (`SPEC-*`/`ADR-*`), oracle và bộ kiểm định tự động chặt chẽ, áp dụng phân tầng 3 mức để tối ưu chất lượng/quota:

1. **Helium (`Gemini 4 Helium (Medium/High)` / `gemini-4-helium-medium`, `gemini-4-helium-high`):** Dùng cho coordinator, `fullrun` sweeps, QA rebase/re-gate, script harness Python (`bundles.py`, `selftest.py`), bộ test conformance/UI, triển khai các task `model: sonnet` (stdlib, sửa lỗi nhỏ/cục bộ) và QA cho các task nhẹ.
2. **Neon (`Gemini 4 Neon (Medium/High)` / `gemini-4-neon-medium`, `gemini-4-neon-high`):** Dùng làm model chính cho triển khai các task compiler lõi (`model: opus`: parser, resolve, typeck, MIR, verifier, optimizer, LIR, x64 codegen, async lowering) và QA vòng 0 (adversarial audit/test) cho các task compiler lõi phức tạp.
3. **Carbon (`Gemini 4 Carbon (High)` / `gemini-4-carbon-high`):** Chỉ dùng khi cần nâng bậc (escalate): chốt đặc tả ngữ pháp/kiến trúc mới (`ADR`), `architect` triage lỗi hóc búa chưa rõ nguyên nhân gốc, hoặc task compiler lõi đã bị `QA FAIL` vòng 1 trên Neon.

### Cách áp dụng & xoay vòng quota trong Antigravity
- Khi khởi tạo hoặc đổi model cho worker qua `swarm` (`action: "add"` hoặc `action: "model"`), truyền trực tiếp mã model:
  - Coordinator / `fullrun` / QA rebase / harness / conformance / task nhỏ (`model: sonnet`) / QA task nhẹ: `model: "gemini-4-helium-medium"` (hoặc `"gemini-4-helium-high"` khi cần kỹ hơn)
  - Compiler lõi (`model: opus`: Frontend/Typeck/MIR/Backend) & QA vòng 0 cho compiler lõi: `model: "gemini-4-neon-medium"` (hoặc `"gemini-4-neon-high"`)
  - Escalate kiến trúc / ADR / triage khó / fix sau `QA FAIL`: `model: "gemini-4-carbon-high"`
- **Xoay vòng quota hai chiều (Gemini 4 ⇄ Claude Opus 5.5):** Khi Gemini 4 hết quota (429 / ≤5%), tự động chuyển coordinator và worker đang chờ sang `claude-opus-5-5-medium` bằng `swarm(action="model", ...)` (giữ nguyên hội thoại, không `kill` rồi `add`, không tính thêm lượt thử). Ngược lại khi Opus hết quota thì tự chuyển lại `gemini-4-helium-medium` / `gemini-4-neon-medium`.
- Khi gọi `invoke_subagent` (`Model: "inherit"`), subagent kế thừa model đang chọn của phiên điều phối tại thời điểm khởi tạo; nếu cần ghim riêng model cho từng vai trò độc lập thì dùng `swarm` hoặc chuyển model bằng `swarm(action="model", ...)`.

## Quy tắc đặt tên subagent / swarm worker theo Task đang chạy

1. **Tên worker / subagent bắt buộc mang mã Task và giai đoạn (`impl` / `qa` / `fix`):**
   - Với `swarm(action="add")`: đặt `name` đúng theo mã task viết thường kèm giai đoạn, ví dụ `t436-impl`, `t436-qa`, `t441-impl`, `t441-qa` (không đặt tên chung chung như `impl-neon` hay `qa-gate`). Khi task/giai đoạn đó kết thúc, dọn worker cũ (`action: "kill"`) để danh sách luôn chỉ hiển thị đúng các task đang chạy.
   - Với `swarm(action="title")`: cập nhật tiêu đề swarm mỗi khi chuyển task/giai đoạn theo mẫu `<TaskID> (<stage>) — <mô tả ngắn>` (ví dụ: `T436 (impl) — Selfhost driver & stage-1 parity`).
   - Với `invoke_subagent`: đặt `Role` bắt đầu bằng mã task, ví dụ `T436-impl: Selfhost driver & stage-1 parity` hoặc `T436-qa: QA Gate T436`.

## Quy tắc tối ưu kiểm định `impl` vs `qa`

- **Giai đoạn `impl`:** Chỉ chạy `build_axiomc.py --stage 3` (khi có sửa `compiler/`), bộ `axtest.py` targeted theo phạm vi task + `--smoke`, `tools/archcheck.py`, `taskctl.py changes <ID>` và `harness_check.py`. **Không** chạy full `taskgate.py` ở bước `impl` để tránh chạy lặp `fixedpoint.test` và selfhost bundles trong working tree chung.
- **Giai đoạn `qa`:** Chạy full `taskgate.py` duy nhất 1 lần trong snapshot sạch `build-snap-<ID>/` (dùng `--cache-dir`).
