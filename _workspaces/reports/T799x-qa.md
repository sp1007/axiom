# T799x QA — Round 0

Gate độc lập trong snapshot `build-snap-T799x`, compiler snapshot, Linux, `-j 2`.
Diff chỉ `compiler/own/unsafe.ax`: index trait items theo symbol (first) và
name|UNSAFE_NAME_KEY (last), giữ scan fallback; không đổi limit/fixture.

## Bằng chứng tự đo
- `own_scaling.py --units 200 --limit 8 --print`: OK, ratio_cpu 6.22,
  ratio_wall 6.12, limit 8.00 (own 200: 0.255s min, 800: 1.558s min).
- Targeted `axtest --filter own_scaling --no-cache`: TOTAL 15 PASS 15 FAIL 0.
- Targeted `axtest --filter unsafe_trait --filter trait_impl --no-cache`:
  TOTAL 9 PASS 9 FAIL 0.
- Smoke: TOTAL 61 PASS 56 FAIL 0 SKIP 5. archcheck 511 file, 0 vi phạm.
  harness_check: HARNESS OK.
- memgate corpus small: MEMGATE PASS 5 workload.
- `taskctl changes T799x` exit 0, stage report + unsafe.ax.

## Đối kháng
- Thiếu `unsafe impl` cho unsafe trait: vẫn chẩn đoán
  `AX_CONC_SAFE_SEND_SHARE_IMPL`, exit 1.
- `unsafe impl` đúng + trait thường cùng chương trình: check exit 0, build hai
  lần byte-identical (`cmp` sạch), chạy exit 0.
- Trait trùng tên trong một scope: `AX_NAME_DUPLICATE`, exit 1, không crash.
- Đột biến kỳ vọng `stdout-contains` của own_scaling.test trong snapshot:
  FAIL 1 đúng chỗ; khôi phục byte-identical.

## Files changed
- _workspaces/reports/T799x-qa.md

VERDICT: PASS round=0
