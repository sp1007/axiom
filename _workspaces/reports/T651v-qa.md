# T651v QA — round 0

Gate độc lập trong snapshot `build-snap-T651v` (compiler `build/axiomc` của snapshot):

- Targeted: `axtest --filter low_memory --no-cache -j 2` — TOTAL 6 PASS 4 FAIL 0 SKIP 2
  (2 skip windows-only TODO(T066e) có sẵn), gồm `low_memory_per_module.test` PASS.
- three_mod `--low-memory --target x86_64-windows` -O0 và -O1: exit 0 cả hai, PE32+
  x86-64 produced (trước sửa: exit 1 `AX_NAME_UNRESOLVED_IMPORT use std.io.println`,
  đúng lỗi CI hosted subset).
- Mem-limit vẫn bắt khi vượt: `--max-memory 1048576` → exit 1
  `AX_DRIVER_MEMORY_LIMIT ... stage source: heap_peak=3699190 exceeds limit=1048576`;
  `--max-memory 1073741824` → exit 0. Việc defer check không làm mất khả năng bắt vượt.
- Smoke TOTAL 59 PASS 54 FAIL 0 SKIP 5; archcheck 511 files 0 violations; HARNESS OK;
  memgate small PASS 5/5 workload.
- Đột biến kỳ vọng stdout trong `check_low_memory_per_module.py` (142→143) trong snapshot:
  FAIL 1 đúng chỗ; khôi phục byte-identical, chạy lại PASS 1/1.
- `taskctl changes T651v` exit 0, stage đúng 2 file (build.ax + report).
- Giới hạn: chứng minh cuối là Windows CI hosted subset sau push (acceptance line 2);
  tại đây là cross-target Windows build + targeted xanh.

## Files changed
- _workspaces/reports/T651v-qa.md

VERDICT: PASS round=0
