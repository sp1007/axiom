# unblock-T528 — catch-up markers outside `paths:`; freestanding emission split into T528a

## Tóm tắt
T528 bị chặn vì bốn test trong `tests/run/fixed_addr_oracle` còn dòng `// native-after: T528` mà thư mục này nằm ngoài
`paths:`. Theo ADR-0005, task bắt kịp native phải có các test đó trong `paths:`, nên đây là thiếu sót của board. Đã thêm
thư mục và mở khóa T528 cho một vòng hoàn tất ngắn (model của task: sonnet).
Báo cáo T528 đáng tin ở phần đã làm nhưng chưa đủ để đóng task:
- Lượt chạy hồi quy trên bản build cuối chưa có kết quả (`T528_suite2.log` dừng ở dòng đầu); báo cáo trỏ tới phần
  "Round notes" không tồn tại. Vòng hoàn tất phải chạy lại đến hết.
- Phần thư viện object/linker chưa được driver/backend gọi. Đã thử trực tiếp: `--profile freestanding` với `@at` vẫn đặt
  hàm và dữ liệu vào section thường, và `--format bin` là tuỳ chọn không tồn tại.
Phần còn thiếu thành task mới T528a (P13, opus), T529, gate T313 và T699a phụ thuộc vào nó. ADR-0065 quy định: ảnh PE không
được âm thầm đặt section ghim sang địa chỉ khác, và địa chỉ từ 4 GiB không bị cắt cụt trong COFF. Không yêu cầu nào của
chủ dự án bị bỏ.

## Findings
- Markers: exactly four files carry `native-after: T528`. No other todo/doing task has them in `paths:`/`locks:`; T527,
  their author, is done. The running T558 does not overlap T528's paths.
- The 11 implementation/test files listed in `T528-report.md` are byte-identical in the main tree and `build-snap-T528`;
  the last build (03:21) is later than the last source edit (02:48) and reached the fixed point.
- `T528_suite1.log`: TOTAL 369 PASS 357 FAIL 0 SKIP 12, but on the build before the last `builder.ax` edit.
- The reported results of the four tests with the marker removed have no log; they were not re-run in this unblock.
- No caller of the absolute-symbol, pinned-section or raw-image functions exists in `compiler/backend` or
  `compiler/driver`. T528's `paths:` never contained those directories.

## Options
1. Only extend `paths:` and finish. Rejected: T528 would close with its stated goal unmet and T529 would fail on it.
2. Widen T528 to backend and driver. Rejected: a second sitting on top of a finished change set.
3. **Chosen:** extend `paths:`, rewrite T528's scope to what it delivers, and split the end-to-end path into T528a
   (ADR-0065; TYPE B).

## Next round for T528
Fresh snapshot, delete the four marker lines, build once, run `tests/link/fixed_addr`, `tests/run/fixed_addr_oracle` and the
report's regression scope to completion, rewrite the report ending `STATUS: COMPLETE`.

## Checks
`taskctl.py lint` OK, `unblock T528` OK, `validate` OK (903 tasks), `harness_check.py` HARNESS OK,
`reqcov.py --strict` COVERAGE OK.

## Files changed
- _workspaces/tasks/todo/T528-e13-6-coff-absolute-symbols-pinned-sections-raw-image.md
- _workspaces/tasks/todo/T528a-e13-6-freestanding-fixed-address-emission-format-bin.md
- _workspaces/tasks/todo/T529-e13-6-fixed-address-vector-uart-conformance.md
- _workspaces/tasks/todo/T313-phase-p13-gate-low-level-systems-unsafe-freestanding-securit.md
- _workspaces/tasks/todo/T699a-e16-14-boot-kernel-capability-spec.md
- spec/decisions/ADR-0065-fixed-address-image-emission.md
- spec/SPEC-55-fixed-address-declarations.md
- spec/requirements/OWNER.md
- spec/ROADMAP.md
- _workspaces/reports/unblock-T528.md
