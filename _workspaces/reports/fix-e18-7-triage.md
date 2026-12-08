# Triage: e18_7_static_lib_conformance (T513 QA finding N1)

## Tóm tắt

- Test `conformance/p18/e18_7_windows_artifacts/e18_7_static_lib_conformance.test` hỏng từ sau T541, không liên quan T513.
- Nguyên nhân: oracle định nghĩa `pub fn leaf_affine` (module m1) không có `@no_mangle`, trong khi module m3 cùng lần biên dịch khai báo `extern "C" fn leaf_affine`. Theo quy tắc T541 (chỉ `extern` và `@no_mangle` được giữ tên C nguyên bản) compiler đổi tên hàm thành `leaf_affine_32`, nên thư mục symbol của `.lib` không còn `leaf_affine`.
- Hành vi compiler đúng theo spec; lỗi nằm ở fixture. T541 đã sửa oracle anh em `tests/link/lib/coff_lib_oracle.py` nhưng sót `tests/conformance/p18`.
- Đã tạo task sửa T777 (chỉ sửa oracle, thêm `@no_mangle`), thêm id vào baseline với task T777.

## Findings

Reproduction (scratch dir under the session scratchpad, not build-snap-T513):
`python tests/conformance/p18/e18_7_windows_artifacts/e18_7_static_lib_oracle.py <compiler> <tmp> <repo>`

- `_workspaces/artifacts/compiler-cache/axiomc2_O1_a15b54322331d416.exe` (pre-T513, built Dec 8 07:58): fails with
  `ValidationError: missing public symbol 'leaf_affine' in archive directory`, deterministic over two runs.
- `build/axiomc2.exe` (Dec 6 15:58, pre-T541): prints `E18-7-STATIC-LIB-CONFORMANCE-OK`.
- Archive index of the failing build (`nm --print-armap multi_strip.lib`): `leaf_affine_32 in m1_leaf_math_with_long_member_name.obj`
  (all other public symbols plain: `entry_compute`, `triple_val`, `lib_renamed_triple`, `dead_*_entry`).
- Attribution by sweep over the compiler cache (O1 binaries since Dec 6 12:00): all pass up to Dec 7 11:07, results
  interleave in the Dec 7 daytime (in-flight task snapshots), and every binary from Dec 7 22:04 onward (T541 snapshot
  and later) fails. Best attribution: commit 7fbb1dc3 (T541) `mb_dedup_mono_names` in `compiler/mir/builder.ax`
  (renames any Axiom fn whose simple name equals an `extern` import, `has_ext`). Pre-T541 intermittent failures in the
  Dec 7 daytime builds were not investigated further (cache binaries are not tied to commits).
- Validation of the fix without touching the repo: a scratch copy of the oracle with `@no_mangle` above
  `pub fn leaf_affine` prints `E18-7-STATIC-LIB-CONFORMANCE-OK` with both the pre-T513 compiler `a15b...` and the
  pre-T541 `build/axiomc2.exe`. The temporary copy placed in the test directory was deleted.

## Decision (TYPE A, no ADR)

Test-fixture fix per the existing T541 rule; no architecture change. Fix task T777 (owner axiom-backend, reviewer
axiom-qa, sonnet/sonnet, priority 20, depends T541+T773, paths = the single oracle file; disjoint from T513's paths).
Baseline entry added with class `fixture-regen`, fix task T777; the fix task removes it in the same commit.

## Files changed

- _workspaces/tasks/todo/T777-fix-e18-7-static-lib-oracle-pub-fn-needs-no-mangle-after-t541.md
- _workspaces/baseline-failures.txt
- _workspaces/reports/fix-e18-7-triage.md

`taskctl.py validate`: OK (845 tasks). `harness_check.py`: HARNESS OK. `reqcov.py --strict`: COVERAGE OK.

STATUS: COMPLETE round=0
