# T651y QA — Classify last Linux sweep ids + harness headings

## Round 0

Gate độc lập trong snapshot `build-snap-T651y` (compiler `build/axiomc`, Linux, `-j 2`):

- Diff đúng 4 file trong paths: 3 dòng mới trong `tests/windows-only.list`
  (`build/std_reach/std_reach.test`, `run/panic_hook_slot/panic_hook_link.test`,
  `run/panic_hook_slot/qa_two_modules.test`), mỗi dòng có lý do nền tảng +
  lifting/follow-up (T659 có thật trong todo; std_reach nêu Linux-host variant);
  `## Acceptance` checklist thêm vào T442b/T651w/T651x, nội dung giữ nguyên.
  Không baseline, không hạ chuẩn.
- Targeted `--filter std_reach --filter panic_hook --no-cache`: TOTAL 29
  PASS 8 FAIL 0 SKIP 21, exit 0 — các leg panic_hook_slot còn lại vẫn chạy.
- `harness_check.py`: HARNESS OK (chỉ còn WARN guard hook tuỳ chọn có sẵn).
- Smoke: TOTAL 59 PASS 54 FAIL 0 SKIP 5. Archcheck: 511 files, 0 violations.
- Đột biến: bỏ đúng 3 dòng mới trong snapshot → FAIL 3 trở lại đúng lỗi nền
  tảng (`AX_TARGET_UNSUPPORTED_OP` @link / --kind dll / PE build trên Linux),
  exit 1; khôi phục list byte-identical (sha256 c982261a… không đổi).
- `taskctl changes T651y` exit 0, stage đúng 4 file + report.

## Files changed

- tests/windows-only.list
- _workspaces/tasks/done/T442b-obj-link-bootstrap-linux-ids.md
- _workspaces/tasks/done/T651w-e16-9-classify-remaining-linux-ids.md
- _workspaces/tasks/done/T651x-e16-9-std-num-io-write-failed.md
- _workspaces/reports/T651y-qa.md

VERDICT: PASS round=0
