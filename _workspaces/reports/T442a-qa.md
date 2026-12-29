# T442a QA — Round 1

Gate độc lập trong snapshot `build-snap-T442a`, compiler `build/axiomc`, Linux, python3, -j2.

## Bằng chứng tự đo
- Targeted `--no-cache --filter qa_obj_link_driver --filter qa_t442`: **TOTAL 4 PASS 2 FAIL 0 SKIP 2, exit 0** (smoke interp + bounds pass; diff native windows-only skip trên Linux, T659).
- Baseline: hai dòng T442a đã bị xoá khỏi `_workspaces/baseline-failures.txt` (diff đúng 2 dòng), không còn id nào của T442a.
- Smoke: TOTAL 60 PASS 55 FAIL 0 SKIP 5, exit 0. Archcheck: 511 file, 0 vi phạm.
- Harness: 4 problem, đều ở task khác (T442b paths/Acceptance, T651w, T651x Acceptance) và tái hiện y hệt ở main tree — có sẵn, không do T442a.
- `taskctl changes T442a`: exit 0, stage đủ 6 file (generator, bounds oracle, 2 golden, baseline, report). Không sửa compiler, không bỏ corpus case, không thêm known_divergent.

## Đột biến golden
Lật một ký tự trong blob base64 dài của `qa_obj_link_driver_smoke.json` trong snapshot: targeted **FAIL 2** (smoke interp exit 102, bounds `smoke_blobs[15] != diff_blobs[15]`), exit 1. Khôi phục từ main tree, sha256 khớp cả hai golden. Golden có răng.

## Phân loại 2 fail rộng
Filter `obj_link_driver` rộng: 8 total, 4 pass, 2 skip, 2 fail (`axiomc_e2e`, `qa_axiomc_cli_edges`, stderr rỗng trong axtest). Chạy oracle trực tiếp cho thấy cả hai chết vì bundle chứa `@link` kernel32 (`GetProcessHeap`/`HeapAlloc`...) không hỗ trợ trên x86_64-linux (`AX_TARGET_UNSUPPORTED_OP`) — cùng lớp nền tảng T659 như các native leg đã phân loại windows-only, nhưng hai id này chưa có trong windows-only.list/baseline. File oracle/test không bị T442a đụng, compiler không đổi, nên đây là fail nền tảng có sẵn, không phải regression. Architect nên phân loại hai id này windows-only (lifting T659) ở task gate sau.

## Giới hạn
Leg native -O0/-O1 của diff bundle skip trên Linux (windows-only); chứng minh native thật chờ Windows CI sau push. Trên Linux: interp smoke + bounds oracle + golden khớp build `--target x86_64-windows`.

VERDICT: PASS round=1
