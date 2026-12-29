# T533b QA — Round 0

Gate độc lập trong snapshot `build-snap-T533b`, compiler `build/axiomc3_O1`, Linux, `-j 2`:

- Diff đúng 2 file trong paths: stub `__ax_modbase` trong `compiler/link/import.ax`
  từ 7 byte `[48 8B 05 0 0 0 C3]` thành 8 byte `[48 8B 05 0 0 0 0 C3]`
  (disp32 đủ 4 byte, REL32 patch tại stub+3 không còn ghi đè `ret`), và oracle
  `tests/link/module_rel_dll/module_rel_dll_oracle.py` thêm kiểm tra cấu trúc stub.
  Không đụng `docs/`, không đụng T313.
- `axtest --filter module_rel --no-cache`: **TOTAL 8 PASS 8 FAIL 0**, WEAK-NATIVE 0.
- Kiểm chứng stub độc lập: build plugin DLL target `x86_64-windows` bằng compiler
  snapshot, parse PE — stub bytes `48 8b 05 89 15 00 00 c3`, kết thúc `c3`,
  disp32 = 0x1589, `stub_rva + 7 + disp == slot_rva 0x3000` (REL32 nhắm đúng slot).
- Đột biến: ghi byte 7 của stub thành `00` (mô phỏng stub 7 byte bị REL32 patch
  ghi đè ret, đúng bytes pre-fix trong report) → oracle FAIL
  `no intact mov-rax/ret modbase stub targeting slot 0x3000`. Oracle có răng.
- Smoke: TOTAL 59 PASS 54 FAIL 0 SKIP 5. Archcheck: 511 files, 0 violations.
- Harness: 4 problem có sẵn (T442b paths/Acceptance, T651w/T651x thiếu heading
  Acceptance), không do thay đổi này.
- `taskctl changes T533b` exit 0, stage đúng 3 file (2 file sửa + report).

Giới hạn nói thẳng: leg chạy thật LoadLibraryW trên Windows chờ CI sau push;
trên Linux là cross-compile + kiểm cấu trúc PE, đúng mẫu T532/T533. Nguyên nhân
gốc (ret bị ghi đè) đã được chứng minh ở mức byte và oracle nay ghim nó mọi host.

## Files changed
- _workspaces/reports/T533b-qa.md

VERDICT: PASS round=0
