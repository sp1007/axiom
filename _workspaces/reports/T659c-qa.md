# T659c QA — round 1

Gate in snapshot `build-snap-T659c` (Linux, python3, `-j 2`), report
`STATUS: COMPLETE round=1`.

- taskgate: exit 0, `TOTAL 233 PASS 207 FAIL 0 SKIP 26`, BASELINE OK,
  WEAK-NATIVE 1 in the run / 0 in the task's own tests; memgate PASS
  (5 workloads) inside taskgate.
- Targeted `build/low_memory --no-cache`: 3/3 PASS, WEAK-NATIVE 0.
- Smoke: 54 PASS / 0 FAIL / 5 skip windows-only.
- archcheck: 534 files, 0 violations. `axiom0_parse_check` OK.
- harness: 5 problems, all pre-existing/other tasks (T314/T558p unknown
  dependency T599g, T559y/T559z no Acceptance, hooksPath `/dev/null`).
- `taskctl changes T659c`: refused only because `build.ax`,
  `target_linux.ax`, `ci-hosted-linux.list` lie inside running tasks
  T659b/T659d paths — accept must not sweep their hunks (shared-tree
  overlap noted in the impl report).
- `ci_hosted.py --check` on the Linux list: 7 problems, none for the new
  `build/low_memory/low_memory_matrix.test` id (line 55); the 6 host-tool
  ids are T659b's and the e16_1 duration note is pre-existing.

Adversarial / acceptance:
- Reviewer matrix `_workspaces/reports/T659c/low_memory_matrix.py` with the
  snapshot compiler on Linux: **0 wrong**.
- New matrix test covers Vec in several modules, cross-module
  `@thread_local`, cross-module `extern "C"` definition, normal and
  `--low-memory`, -O0/-O1, and duplicate strong `@no_mangle` still
  `AX_LINK_DUPLICATE_SYMBOL` in both modes.
- T659b task file is back on the board (`_workspaces/tasks/doing/`).
- Mutation: expected stdout `1241`→`9999` in the matrix checker made the
  test FAIL; restored byte-identical and PASS again.

Not verified: Windows leg / `axiom0 build` on the bundle (CI decides);
self-build fixed-point/peak numbers are from the impl report (stage-3
FIXED-POINT O1 OK, peak 381.6 MB), not re-run in QA.

VERDICT: PASS round=1

## QA vòng 1 — chạy độc lập bổ sung (Linux, python3, -j 2)

Snapshot refresh `taskctl.py snapshot T659c`: HEAD fe99a837 + 10 file của T659c, bundles regenerated (47 generator, 166 file); compiler snapshot khớp nguồn (`build_axiomc.py --stage 3` FIXED-POINT O1 OK, sha256 9c24f958…, inputs khớp). Mọi gate trong `build-snap-T659c`:

- taskgate exit 0: `TOTAL 233 PASS 207 FAIL 0 SKIP 26 XFAIL 0`, baseline OK, failing ids none, WEAK-NATIVE 0 trong test của task (1 ở test khác), cache mismatch none, deferred 2 id selfhost/obj_link_driver; memgate PASS (corpus small, M2, 5 workload) trong taskgate.
- smoke riêng: `TOTAL 59 PASS 54 FAIL 0 SKIP 5` (5 SKIP windows-only, không phải PASS), WEAK-NATIVE 0.
- archcheck 534 file 0 violation; `axiom0_parse_check --root build-snap-T659c` OK.
- targeted `build/low_memory --no-cache`: 3/3 PASS, WEAK-NATIVE 0 (plain/tls/no_mangle × -O0/-O1 × normal/`--low-memory`; duplicate strong `@no_mangle` vẫn `AX_LINK_DUPLICATE_SYMBOL` cả hai chế độ).
- harness_check: 5 problem không thuộc T659c (T314/T558p unknown dependency T599g, T559y/T559z thiếu Acceptance, hooksPath=/dev/null).
- ci_hosted `--check` list Linux: exit 1, 7 problem — 6 id explicit T659b bị rule host-tool loại (ci_hosted.py của T659b không trong snapshot) + ghi chú thời lượng e16_1; id T659c dòng 55 không có problem. Accept phải đi cùng/sau phần ci_hosted của T659b thì `--check` mới xanh.

Đối kháng riêng: chương trình 4 module tự viết (alpha/beta/gamma/main) — heap lồng `Vec<Vec<i64>>`, `Vec<Box2>` có Drop, `Vec<i64>` 500/2000 ở module khác, `@thread_local` sửa xuyên module, static thường, `@no_mangle pub extern "C" fn` định nghĩa ở beta gọi từ gamma/main. Cả -O0/-O1 × có/không `--low-memory` (x86_64-linux) cùng stdout/exit đúng tính tay: `A1;A2;40618 / 213 / 93 / 105 / 8 / 2000`, exit 7. Matrix gốc của reviewer: `0 wrong`.

Đột biến: `WANT = (42, …)` → `(43, …)` trong bản snapshot của checker → FAIL đúng kỳ vọng (`plain -O0 [] run: (42, …) != (43, …)`); khôi phục byte-identical (sha256 590a5e56… khớp cây chính).

Ghi nhận: `build.ax`/`target_linux.ax` chứa hunk T659b/T659d đã QA PASS, `ci-hosted-linux.list` chứa block id T659b + 2 exclude closure_refill — không sửa, accept không cuốn phần ngoài T659c ngoài hunk TLS-linkage report đã nêu. Task file T659b đã lại trên board; comment `LOW_MEM_UNIT_MAX_BYTES=3200000` ghi đúng 3.2 MB/405.2 MB/1.58x. Chưa kiểm: leg Windows, `axiom0 build` bundle (CI quyết); self-build `--low-memory` lấy từ report, QA không chạy lại; SKIP không phải PASS.

VERDICT: PASS round=1
