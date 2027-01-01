# T558z QA — nested closure sibling refill unwind

Gate vòng 0 trong snapshot `build-snap-T558z` (Linux, `-j 2`), report
`STATUS: COMPLETE round=0`:

- Taskgate: exit 0, axtest TOTAL 1263 PASS 1081 FAIL 0 SKIP 182 XFAIL 0,
  BASELINE OK, WEAK-NATIVE 0 trong test của task; memgate PASS 5 workload
  (milestone M2); archcheck sạch trong taskgate.
- Targeted `closure_refill` `--no-cache`: TOTAL 135 PASS 49 FAIL 0
  SKIP 86 (leg native windows-only, không phải PASS), WEAK-NATIVE 0.
- `conformance/p15`: TOTAL 194 PASS 178 FAIL 0 SKIP 16.
- Smoke: TOTAL 57 PASS 52 FAIL 0 SKIP 5 (windows-only), WEAK-NATIVE 1
  (không thuộc test của task).
- archcheck: 534 file, 0 violations.
  `axiom0_parse_check --root build-snap-T558z`: `AXIOM0-PARSE OK`.
- `harness_check`: 3 problem có sẵn (T559y/z thiếu Acceptance,
  hooksPath `/dev/null`), không thuộc T558z.
- `taskctl changes T558z`: chỉ bị từ chối vì `compiler/own/unsafe.ax`
  nằm trong paths của T599g đang chạy; accept cần xử lý chồng paths,
  không quét hunk của task khác.
- Ba chương trình review chạy trực tiếp interp `--panic unwind`:
  `outer_panics.ax` in `d1 d20` exit 101 sau `panic: boom`;
  `inner_panics_ok.ax` in `d1 d20 d2` exit 101;
  `outer_panics_vec.ax` exit 101.

Đối kháng riêng (kỳ vọng tính tay):

- Lồng ba tầng: closure ngoài refill `h.a`, giữa refill `h.b`, trong
  refill `h.c`, panic ở refill ngoài: `d1 d20 d30`, exit 101 — đúng,
  không abort `panic in a destructor`.
- Closure ngoài đã là candidate qua biến khác: refill `g` (7→8) rồi
  refill `h.a` quanh closure trong refill `h.b`, panic ở `h.a`:
  `d7 d1 d8 d20`, exit 101 — đúng số drop, không leak/double.

Đột biến: thêm `d99` vào kỳ vọng stdout của
`unwind_nested_sibling_outer.ax` trong snapshot cho FAIL
(TOTAL 3 PASS 0 FAIL 1 SKIP 2); khôi phục byte-identical (`cmp` sạch)
xanh lại PASS 1/0/2.

Chưa kiểm: leg native `-O0`/`-O1` `--panic unwind` và fuzz ba mode
đầy đủ (windows-only trên host Linux này, CI Windows quyết);
`axiom0 build` trên bundle là gate accept.

VERDICT: PASS round=0
