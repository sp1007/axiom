# T533c QA — module_rel host exit 13 vs 42

## Round 0

Gate độc lập trong snapshot `build-snap-T533c`:

- Phép tính oracle tự kiểm từ nguồn: `plugin_run(40) = host_add(40,2)=42 +
  gold 41 (40 khởi tạo, +1 trong plugin) + self_ping(0)=plugin_ping(0)=1 → 84`.
  Điều kiện host cũ `v == 83` sai, host đi nhánh else exit 13 đúng như CI;
  sửa `v == 84` và marker `PLUGIN_RET 84` là chính xác, không hạ chuẩn.
- `axtest --filter module_rel --no-cache -j 2`: TOTAL 8 PASS 8 FAIL 0,
  WEAK-NATIVE 0.
- Đối chiếu stdout CI thật (`PLUGIN_RET 84 / GOLD 41 / BAD_NULL`) với marker
  đã sửa: khớp cả ba; marker đột biến `PLUGIN_RET 85` vắng mặt đúng kỳ vọng.
- Đột biến cấu trúc trong snapshot (export `plugin_run_mutated`): targeted
  FAIL 1/1, khôi phục byte-identical — oracle còn răng trên Linux.
- Smoke TOTAL 58 PASS 53 FAIL 0 SKIP 5; archcheck 511 file 0 vi phạm;
  harness HARNESS OK; `taskctl changes T533c` exit 0.
- Diff đúng một file oracle, không sửa compiler. Leg chạy Windows thật chờ
  CI hosted subset sau push làm chứng minh cuối.

## Files changed
- tests/link/module_rel_dll/module_rel_dll_oracle.py
- _workspaces/reports/T533c-qa.md

VERDICT: PASS round=0
