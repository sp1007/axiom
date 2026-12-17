# Architect report — T577 follow-up tasks

## Tóm tắt
T577 (interpreter `catch_unwind` với `@lang(host_intrinsic)`) đã được accept; báo cáo impl và QA của nó ghi nhận 4 lỗi
có sẵn ở phía NATIVE/interp mà T577 không sửa. Đã tạo 4 task fix (phase P13, id lấy từ khối P14 vì khối T500–T549
đã hết) và thêm cả 4 vào `depends` của gate T313:
- T584 (semantics, opus): `Box<T: Drop>` trong field struct / `Option` dưới `--panic unwind` làm exe native import
  `Box.dll` không tồn tại (không khởi động được). Thêm `tests/run/catch_unwind_box/box_nested_struct_option_unwind.ax`.
- T585 (backend, opus): payload panic native nằm trong ô toàn cục của runtime unwind (`compiler/link/import.ax`), nên
  các thread panic đồng thời nhận nhầm thông điệp của nhau (~1/5 lần chạy) -> payload theo từng thread.
- T586 (backend, opus): panic không bắt trong thread con dưới `--panic unwind` làm cả process thoát 127. Quyết định theo
  SPEC-54 AXS-PAN-004 mục 3: đó là cái chết của thread (được chứa), `join` báo lỗi, process và thread khác chạy tiếp;
  chỉ panic chạm `main` mới thoát 101. Giống interpreter và native `--panic abort` (T538). Phụ thuộc T585 và T536b
  (cùng sửa `std/sys/windows/thread.ax`, `std/thread/mod.ax`).
- T587 (semantics, sonnet): điều tra/sửa lỗi nhỏ interpreter báo `out-of-bounds pointer access` khi thread con đọc ngữ
  cảnh `heap_alloc(8, 8)`; phụ thuộc T557 chỉ để không hai task cùng sửa `compiler/interp/interp.ax`.
T536 KHÔNG phụ thuộc vào các task này (bằng chứng T577: 199/199 kể cả native, không có ca Box lồng + unwind).

## Decisions
| Item | Class | Decision | Options considered |
|------|-------|----------|--------------------|
| 1 Box.dll native | TYPE A | task fix semantics (cleanup-path drop glue của field Box), root cause để engineer xác định | sửa `std/alloc/box.ax` (loại: interp đúng, std đúng, lỗi ở drop-glue của cleanup path); gộp vào T514p (loại: khác phạm vi) |
| 2 thread uncaught panic | TYPE B (làm rõ, không đổi spec) | thread death được chứa; `join` = Err/nonzero; process thoát 101 chỉ khi panic chạm `main` | thoát cả process 101 (loại: trái AXS-PAN-004.3, REQ-CONC-081, AFAIL-48..49, và lệch interp + abort-mode native) |
| 3 message slot | TYPE A | payload theo thread; các hướng (ExceptionInformation / TEB slot / TLS) để engineer chọn và ghi lại | giữ ô toàn cục + khoá (loại: panic path không được chặn/không heap) |
| 4 interp 8-byte ctx | TYPE A | task điều tra nhỏ, có thể kết luận lỗi ở chương trình thử | ghi chú vào báo cáo thôi (loại: chưa chẩn đoán, có thể là lỗi interp thật) |

- Không cần ADR: không có mâu thuẫn nguồn; mục 2 áp dụng đúng SPEC-54 AXS-PAN-004.3. Revisit: no.
- Id: `taskctl.py new-id --phase P13` báo hết khối T500–T549; dùng `--phase P14` (khối T550–T599) như T576/T577.
- Chồng đường dẫn: T584 chia `compiler/mir/drop.ax`, `compiler/lir` với T514p (paths) và T536a (lock) — scheduler tuần tự
  hoá; T586 chia thread.ax/mod.ax với T536b (qua depends); T587 chia interp.ax với T557 (qua depends). Không task nào
  đụng `tools/*` (T780), `compiler/driver/opts.ax`, `pipeline.ax`, `std/process/memory.ax` (T778).
- `locks` không được snapshot: T584 ghi rõ phải chuyển file từ `locks` sang `paths` nếu root cause nằm ở đó.

## Validation
`taskctl.py lint` (5 file) OK; `taskctl.py validate` OK (900 tasks); `harness_check.py` HARNESS OK; `reqcov.py --strict`
COVERAGE OK (gaps: 0).

## Files changed
- _workspaces/tasks/todo/T584-fix-native-unwind-box-in-struct-or-option-imports-box-dll.md
- _workspaces/tasks/todo/T585-fix-native-unwind-panic-message-slot-shared-between-threads.md
- _workspaces/tasks/todo/T586-fix-native-unwind-uncaught-panic-in-spawned-thread-kills-process.md
- _workspaces/tasks/todo/T587-fix-interp-thread-ctx-8-byte-heap-alloc-out-of-bounds.md
- _workspaces/tasks/todo/T313-phase-p13-gate-low-level-systems-unsafe-freestanding-securit.md
- _workspaces/reports/arch-t577-followups.md
