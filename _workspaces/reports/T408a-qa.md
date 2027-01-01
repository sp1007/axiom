# T408a QA

## Round 1

Gate trong snapshot `build-snap-T408a` (Linux, `-j 2`, compiler stage-2 của snapshot):

- `taskctl changes T408a`: exit 0, đúng 17 file đã liệt kê, không REFUSED.
- Taskgate: exit 1, `TOTAL 1131 PASS 787 FAIL 2 SKIP 342 XFAIL 0`, WEAK-NATIVE 0 trong test của task, archcheck sạch, memgate PASS 5 workload. Hai fail mới ngoài baseline:
  - `run/unsafe/oracle_ub/qa_ub_data_race.ax` [interp]: exit 0, kỳ vọng 125.
  - `run/unsafe/oracle_ub/qa_pin_ub_kind_data_race.test`: exit 0, kỳ vọng 125.
- Targeted `e11_2_atomics interp_call_order atomics_oracle --no-cache`: `TOTAL 47 PASS 47 FAIL 0 SKIP 0`, WEAK-NATIVE 0; race trồng sẵn trong hai nhóm này vẫn bị báo.
- Smoke: `TOTAL 59 PASS 54 FAIL 0 SKIP 5` windows-only, WEAK-NATIVE 0.
- Memgate riêng: PASS 5 workload.
- Archcheck: 534 file, 0 vi phạm.
- `axiom0_parse_check --root .` trong snapshot: OK.
- Harness: 3 problem có sẵn (T559y/T559z thiếu Acceptance, hooksPath `/dev/null`).

Đối kháng riêng:

- Chương trình review `names.ax` interp cho `head body tail sum 3`, exit 0; `race.ax` cho `3`, exit 0.
- Hàm thường tên `oracle_set_seed`, `oracle_join_all`, `t8`, `thread99` gọi tuần tự cho `seed join t8 t99`, exit 0 — tên không còn đổi cách chạy.
- Đột biến kỳ vọng stdout `sum 3` → `sum 4` trong snapshot: FAIL cả 3 mode interp/native/native-O1; khôi phục byte-identical (sha256 `a5022387…`) xanh lại 3/3.

FAIL vì acceptance chưa đủ:

1. `tests/run/unsafe/oracle_ub/qa_ub_data_race.ax:12,17` vẫn dựa vào tên `thread_0_writer`/`thread_1_reader` để mô phỏng hai luồng; sau khi bỏ luật tên, race trồng sẵn không còn bị báo (exit 0 thay vì 125), kéo theo `qa_pin_ub_kind_data_race.test`. Thư mục này ngoài `paths:` hiện tại — architect cần mở paths `tests/run/unsafe/oracle_ub` để gắn `@oracle_thread(0)`/`@oracle_thread(1)` (không làm yếu kỳ vọng), rồi gate lại. Đây đúng loại race trồng sẵn acceptance yêu cầu vẫn phải báo.
2. Acceptance còn thiếu bằng chứng theo report impl: renaming fuzz 200 chương trình chưa xong, full `run/`/`ui/`/`conformance/` chưa chạy, fixed-point chưa xong. Taskgate affected-set không thay các mục này.

Chưa kiểm: leg Windows/`axiom0 build` trên bundle (CI quyết).

VERDICT: FAIL round=1

## Round 2

Gate in snapshot `build-snap-T408a` (Linux, `-j 2`):

- taskgate exit 0: TOTAL 1131 PASS 789 FAIL 0 SKIP 342, BASELINE OK,
  WEAK-NATIVE 0 in the task's own/changed tests.
- memgate PASS (5 workloads, milestone M2).
- Targeted `e11_2_atomics interp_call_order atomics_oracle oracle_ub`
  `--no-cache`: TOTAL 212 PASS 196 FAIL 0 SKIP 16 windows-only,
  WEAK-NATIVE 0. Planted races still reported (oracle_race_* /
  qa_ub_data_race exit 125 expectations pass).
- Smoke: TOTAL 61 PASS 56 FAIL 0 SKIP 5 windows-only.
- archcheck: 534 files, 0 violations.
- `axiom0_parse_check --root build-snap-T408a`: OK.
- harness_check: 3 pre-existing problems (T559y/T559z no Acceptance,
  core.hooksPath /dev/null), none from this task.
- `taskctl changes T408a`: exit 0, exactly the files listed in the report.

Adversarial (independent, snapshot stage-3 compiler):

- Reviewer programs: `names.ax` interp prints `head body tail sum 3`
  exit 0; `race.ax` interp prints `3` exit 0 — native order, no false race.
- Own program with `t0`, `t7_worker`, `thread_main` chained by value:
  interp prints `abc6` exit 0, call order preserved.

Mutation: expected stdout `sum 3` -> `sum 4` in
`names_are_not_threads.ax` gives FAIL 3/3; restored byte-identical
(sha256 verified) and green again 3/3.

Not verified: Windows leg / `axiom0 build` bundle (CI decides);
renaming fuzz 200 and FIXED-POINT taken from impl report round 2
(not rerun here).

VERDICT: PASS round=2
