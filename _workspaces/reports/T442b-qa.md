# T442b QA — Round 0

Gate độc lập trong snapshot `build-snap-T442b` (compiler `build/dir_seed_A_O1/axiomc_A`, `-j 2`, `--no-cache`):

- Targeted 7 id (reduced_compiler, stage1_bootstrap, fixedpoint, axiomc_e2e, qa_axiomc_cli_edges, qa_obj_link_driver_smoke, qa_t442_obj_link_driver_bounds): **TOTAL 7 PASS 2 FAIL 0 SKIP 5**, WEAK-NATIVE 0 — smoke và bounds pass thật, năm id phân loại skip.
- Cả 5 dòng windows-only mới đều có lý do nền tảng cụ thể và follow-up: reduced_compiler (stub list ghi trên Windows bundle; follow-up Linux stub list/seed-chain variant), fixedpoint và stage1_bootstrap (axiom0 chỉ Windows host có; follow-up seed-chain variant), axiomc_e2e và qa_axiomc_cli_edges (Windows bundle, `@link` chưa hỗ trợ x86_64-linux, T659). Không baseline, không hạ chuẩn; test vẫn chạy trên Windows CI.
- Smoke: TOTAL 59 PASS 54 FAIL 0 SKIP 5. Archcheck: 511 file, 0 vi phạm.
- Harness: 3 problem định dạng có sẵn (T442b/T651w/T651x thiếu heading Acceptance trong task file), không do thay đổi này; không chặn gate.
- Đột biến: bỏ dòng `stage1_bootstrap` khỏi list trong snapshot đưa FAIL 1 trở lại đúng lỗi `--stage0 needs axiom0, which only a Windows host has`, list khôi phục byte-identical.
- `taskctl changes T442b` exit 0, stage đúng `tests/windows-only.list` + report.

## Files changed
- tests/windows-only.list
- _workspaces/reports/T442b-report.md
- _workspaces/reports/T442b-qa.md

VERDICT: PASS round=0
