# T558y QA — refill flag identity across closures

Gate vòng 0 trong snapshot `build-snap-T558y` (Linux, `-j 2`), report
`STATUS: COMPLETE round=0`:

- `taskctl changes T558y`: exit 0, đúng 20 file trong paths + report.
- `harness_check`: 12 problem đều có sẵn/thuộc task khác (T559y/z, T564y/z,
  T663z thiếu front-matter, hooksPath), không thuộc T558y.
- `axiom0_parse_check --root build-snap-T558y`: `AXIOM0-PARSE OK`.
- `archcheck`: 534 file, 0 violations.
- Targeted `closure_refill` `--no-cache`: TOTAL 126 PASS 46 FAIL 0 SKIP 80
  XFAIL 0, WEAK-NATIVE 0. 80 skip là leg native `[native]`/`[native-O1]`
  windows-only trên x86_64-linux — skip, không phải PASS.
- `conformance/p15`: TOTAL 194 PASS 178 FAIL 0 SKIP 16.
- Smoke: TOTAL 59 PASS 54 FAIL 0 SKIP 5 (windows-only).
- Taskgate: exit 0, axtest TOTAL 1252 PASS 1076 FAIL 0 SKIP 176;
  memgate PASS 5 workload.
- 13 chương trình `_workspaces/reports/T558y/` chạy trực tiếp bằng
  interpreter `--panic unwind`: cả 13 khớp stdout kỳ vọng trong bảng của
  task (gồm `ok_a_b` không panic `d1 d20 d2 d21`, hai chương trình
  whole+member chạy đúng, không `AX_VERIFY_MISSING_DROP`).

Đối kháng riêng (kỳ vọng tính tay từ mô hình drop):

- Ba closure chồng lấp trên 3 thành viên, closure hai thành viên gọi hai
  lần, closure một thành viên dùng lại thành viên đã refill:
  `d1 d10 d2 d11 d12 d100 d101 d3 d13 d102`, exit 0 — đúng số drop, không
  leak/double.
- Thành viên lồng nhau `h.inner.v` + `h.other`, panic ở lần refill thứ hai
  của `h.inner.v`: `d1 d20 d2 d21 d3 d22`, exit 101 — đúng.

Đột biến: thêm một `d21` vào kỳ vọng stdout của
`unwind_xclos_ok_a_b.ax` trong snapshot cho FAIL (TOTAL 3 PASS 0 FAIL 1
SKIP 2); khôi phục byte-identical (`cmp` sạch) xanh lại PASS 1/0/2.

Chưa kiểm: leg native `-O0`/`-O1` `--panic unwind` trên host Linux này
(windows-only, CI Windows quyết); `axiom0 build` trên bundle là gate
accept, không chạy lại ở QA này (impl đã báo FIXED-POINT stage 3 trong
snapshot).

VERDICT: PASS round=0
