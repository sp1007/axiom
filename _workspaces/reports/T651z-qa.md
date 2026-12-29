# T651z QA — Round 0

Gate độc lập trong snapshot `build-snap-T651z` (Linux, python3, -j 2), compiler
`build/axiomc` của snapshot. Diff đúng 4 file trong report: bảng open-file +
futex mutex (`std/sys/linux/io.ax`), mutex cho listing table (`fs.ax`), env
name >254 trả -4 (`process.ax`), bundle provider theo host target
(`tests/selfhost/bundle_common.py`). Không phân loại, không hạ chuẩn.

## Bằng chứng tự đo

- Targeted `--no-cache -j 2 handle_tables env_name opcode_semantics`:
  **TOTAL 8 PASS 8 FAIL 0 SKIP 0**, WEAK-NATIVE 0. Trong đó handle_tables
  phủ giới hạn 253 file rồi -9, 64 listing, double-close bị từ chối đúng
  một lần và contention không segfault; env_name khớp -4 cả 3 leg;
  opcode_semantics build được trên Linux.
- Đột biến nguyên nhân: nới ngưỡng env `name_len > 254` thành `> 255` trong
  snapshot → env_name FAIL 2/3 đúng biên 255 (-1 thay -4), khôi phục
  byte-identical (`cmp` sạch).
- Smoke: TOTAL 61 PASS 56 FAIL 0 SKIP 5. Archcheck: 511 file, 0 vi phạm.
  Harness: OK (1 WARN guard hook tuỳ chọn có sẵn).
- Memgate corpus small: PASS cả 5 workload.
- `taskctl changes T651z` exit 0, stage đúng 4 file + report.

## Files changed

- _workspaces/reports/T651z-qa.md

VERDICT: PASS round=0
