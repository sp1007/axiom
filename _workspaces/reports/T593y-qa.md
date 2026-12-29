# T593y QA

## Round 0

Gate độc lập trong snapshot `build-snap-T593y` (Linux, python3, -j2, compiler
`build/axiomc` của snapshot):

- `box_across_await` xanh: interp PASS với stdout kỳ vọng nguyên vẹn (Box drop
  đúng một lần, thứ tự ngược); native/native-O1 SKIP windows-only trên Linux
  (`--panic unwind`), leg quyết định là Windows CI sau push. Targeted
  `box_across_await panic_after_await mut_view_hole --no-cache`: TOTAL 54
  PASS 26 FAIL 0 SKIP 28, WEAK-NATIVE 0.
- Taskgate (`tools/taskgate.py --task T593y`, change set `compiler/mir/drop.ax`):
  exit 0, axtest TOTAL 918 PASS 826 FAIL 0 SKIP 92, BASELINE OK, failing ids
  none, WEAK-NATIVE 0 trong own/changed tests.
- Memgate PASS 5 workload (b1–b4, milestone M2, linux-x86_64).
- Smoke: TOTAL 60 PASS 55 FAIL 0 SKIP 5. Archcheck 511 file, 0 violations.
  Harness OK. `taskctl changes T593y` exit 0, stage đúng
  `compiler/mir/drop.ax` + report.
- Đối kháng hole thật trong async: probe riêng (local droppable sống qua
  await, sau resume mở hole `p.r = boom(p.r)`, boom panic) cho
  `resumed / boom / drop` rồi abort exit 101, không tới `worker=`/`end` —
  hole của user trong async vẫn abort, drop đúng một lần; fix không nới
  kiểm tra T590.
- Đột biến kỳ vọng stdout `drop tok 9`→`drop tok 8` trong
  `box_across_await.ax`: FAIL interp đúng byte lệch; khôi phục byte-identical
  (sha256 khớp bản gốc) và chạy lại xanh TOTAL 3 PASS 1 FAIL 0 SKIP 2.

VERDICT: PASS round=0
