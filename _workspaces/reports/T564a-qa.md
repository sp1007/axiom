# T564a QA — round 1

Snapshot `build-snap-T564a` (khớp cây chính ở 8 file code), Linux, `python3 -j 2`.
Report impl `STATUS: COMPLETE round=1` đọc nhưng kiểm lại độc lập.

## Gate

- taskgate `--task T564a -j 2`: **exit 0** — `TOTAL 1679 PASS 1397 FAIL 0
  SKIP 282`, BASELINE OK, failing ids: none, WEAK-NATIVE 0 ở test của task;
  memgate PASS 5 workload; archcheck 536 file, 0 violation. Fail vòng 0
  `selfhost/verify/qa_verify_mir` đã hết: exemption drop-flag không đọc đã
  gỡ khỏi `compiler/verify/verifier.ax` (0 chỗ `verify_drop_flag_is_read`),
  verifier không bị nới.
- Targeted `--no-cache`: `run/iter_gen ui/iter_gen selfhost/interp_opt
  selfhost/own_mir_verify selfhost/verify/qa_verify_mir run/closure_capture
  run/closure_forms ui/closure_forms ui/closure_nested_capture
  run/thread_capture_escape ui/move_out_view std/thread run/derive_bodies`
  → `TOTAL 483 PASS 449 FAIL 0 SKIP 34` windows-only, WEAK-NATIVE 0.
- Smoke: `TOTAL 57 PASS 52 FAIL 0 SKIP 5` windows-only.
- archcheck riêng: 536 file sạch. `axiom0_parse_check`: OK.
- `taskctl changes T564a`: exit 0, đúng file liệt kê. harness: 3 problem có sẵn.
- Fixed-point lấy từ report impl (sha256 `87c5910a…`), không build lại.

## Đối kháng riêng

- Chương trình riêng: `flatten` qua inner rỗng, yield qua biến, nhánh if/else
  cùng `gen fn`, rồi `map(filter(flatten(...)))` closure capture — in
  `120 122 130` đúng tính tay ở interp, `-O1` và native `-O2`.
- Âm tính: yield hai generator khác nhau qua biến bị từ chối
  `AX_TYPE_MISMATCH` kèm help đúng, không tới linker.
- Đột biến kỳ vọng stdout `10 20 30` → `10 20 31` trong
  `capturing_closures.ax` (bản snapshot): FAIL 3/3 mode; khôi phục
  byte-identical, xanh lại 3/3.

## Chưa kiểm

Leg Windows/`axiom0 build` bundle (CI quyết); 34 test targeted và 5 smoke
SKIP windows-only không phải PASS.

VERDICT: PASS round=1
