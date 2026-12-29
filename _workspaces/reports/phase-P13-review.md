# Phase Review — `P13-low-level-systems-unsafe-frees` (Low-Level Systems, Unsafe, Freestanding, Security)

## Tóm tắt

Báo cáo thẩm định tại cổng phase `T313` (QA) trên snapshot sạch `build-snap-T313`
(HEAD `3d5d7114`, compiler dựng lại 3 tầng `--stage 3` đạt điểm bất động O1
`f9e61fe18c6b13d8e17738a46f39267c5aedbabd772fada55259f4baa193bbdc`, 7.991.808 byte,
peak ~857 MB mỗi stage).

1. **Cả 65 task phụ thuộc của `T313` đều `done`** (T213, T500–T538 và các task
   hậu tố, T541a, T548a, T576, T577, T584–T587, T778, T780, T781).
2. **Conformance P13 xanh trên Linux**: `tests/conformance/p13/**` với
   `--no-cache -j 2`: **204 kết quả = 142 PASS, 0 FAIL, 62 SKIP, 0 XFAIL,
   `WEAK-NATIVE 0`, `BASELINE OK`**. SKIP là các leg native chỉ chạy trên
   Windows theo `tests/windows-only.list` (chủ yếu unwind E13.5), không phải
   xfail che spec gap.
3. Một fail thật được sửa trong gate: oracle `freestanding_fw.test` (E13.6)
   dựng pinned section theo target mặc định của host; trên Linux
   (`x86_64-linux`) `@at` pin bị từ chối. Oracle nay ghim
   `--target x86_64-windows` (pinned section là tính chất PE/COFF) và kiểm
   cùng artifact trên mọi host.
4. **Truy vết yêu cầu**: `reqcov.py --phase P13-low-level-systems-unsafe-frees`
   báo 443 yêu cầu; dòng duy nhất chưa `done` là `REQ-SEC-123` do chính gate
   này sở hữu. `reqcov.py --strict`: `gaps: 0`, `COVERAGE OK`.
   `harness_check.py`: `HARNESS OK`. `tools/archcheck.py`: 511 file, 0 vi phạm.
5. Đột biến kiểm chứng native: `kernel_profile_boot.ax` `exit: 59` → `60`
   trong snapshot cho `TOTAL 3 PASS 0 FAIL 3`, khôi phục nguyên byte.

Kết luận và số liệu full sweep: xem mục 3 và báo cáo `T313-report.md`.

---

## 1. Scope and inputs

- Dependencies: all 65 `depends` of `T313` verified in `_workspaces/tasks/done/`.
- Snapshot: `taskctl.py snapshot T313` → `build-snap-T313` on HEAD `3d5d7114`
  (47 generators, 163 files regenerated).
- Compiler: `python3 tools/build_axiomc.py --out build --stage 3` inside the
  snapshot; `FIXED-POINT (O1) OK`, sha256 `f9e61fe1…`, 7,991,808 bytes.
  Stage peaks ~857 MB. (First stage waited 600 s for memory at 422 MB free,
  then proceeded; recorded, not a failure.)

## 2. Epic exit criteria (`spec/ROADMAP.md` §3 P13)

Command (inside `build-snap-T313`):
`python3 tools/axtest.py --compiler build/axiomc2 --no-cache -j 2 --exclude-requires axiom0-internal --baseline _workspaces/baseline-failures.txt conformance/p13`

Result: `TOTAL 204 PASS 142 FAIL 0 SKIP 62 XFAIL 0`, `BASELINE OK`, `WEAK-NATIVE 0`,
`WINDOWS-ONLY skipped 62`. Index: `tests/conformance/p13/README.md`.

| Epic | Evidence | Result |
|---|---|---|
| E13.1 Unsafe & UB | `e13_1_unsafe_ffi_addr` (UB-01/02/03/06/07/08, FFI ABI, REQ-OWNER-008 addr) | 33 PASS, 12 SKIP |
| E13.2 Volatile/MMIO/layout | `e13_2_volatile_mmio_layout` | 24 PASS |
| E13.3 Freestanding runtime | `e13_3_freestanding_runtime` (kernel boot without std = phase exit) | 17 PASS, 3 SKIP |
| E13.4 Security profiles | `e13_4_security_profiles` | 26 PASS, 2 SKIP |
| E13.5 Panic & unwinding | `e13_5_panic_unwinding` | 31 PASS, 43 SKIP (Windows native unwind legs) |
| E13.6 Fixed-address `@at` | `e13_6_fixed_addr` (vector table + UART oracle, native placement) | 8 PASS, 2 SKIP |
| E13.7 Module-relative | `e13_7_module_relative` (interp + structural PE; live LoadLibraryW on Windows CI) | 3 PASS |

## 3. Full suite sweep

Tier-1 non-selfhost sweep (5,154 ids, `--gate -j 2`, cache on) run in the
snapshot; Tier-2 full `--no-cache` incl. `tests/selfhost/**` is the phase-gate
tier per `fullrun.py plan --full`. Results and classification of any failure
outside `_workspaces/baseline-failures.txt` are recorded in `T313-report.md`.
Known pre-existing Linux-host failures from recent QA gates (not P13
regressions, each reproduced with the pre-task compiler): diag bundle native
legs (`qa_diag_codes/emitter/format_json`, `@link("kernel32")`), PE/COFF ids
(`fixed_addr_coff_link`, `pinned_zero_with_others`, `link_hygiene`,
`qa_pe_headers_and_linker_diff`, `qa_pe_local_symbols`), and
`perf/own_scaling/own_scaling.test` (ratio ~10x vs limit 8.00 at `-j 1`).
These need windows-only classification or fix tasks before a Linux full suite
can be green; Windows CI hosted subset (step 12) is also currently red with
the failing test not readable from outside.

## 4. Governance and traceability

- `reqcov.py --phase P13-low-level-systems-unsafe-frees`: 443 requirements,
  only `REQ-SEC-123` (this gate) not done.
- `reqcov.py --strict`: requirements 32315, gaps 0, `COVERAGE OK`.
- `harness_check.py`: `HARNESS OK` (one pre-existing WARN: optional guard hook).
- `tools/archcheck.py`: 511 files, 0 violations.

## 5. Follow-ups for the architect

- Classify or fix the pre-existing Linux full-suite failures listed in §3
  (windows-only entries with lifting tasks, or baseline lines with fix tasks).
- Identify the Windows CI hosted-subset failure (step 12, runs #319/#320)
  from the `ci-logs` artifact; it predates the P13 closing tasks.
- Spec drift / shortcuts to retire: none found in the P13 conformance surface
  beyond the host-target oracle fixed in this gate.

## Round 1 update (2026-12-29, HEAD 8eae0a01)

T651u/T799x/T651v done. Conformance P13 again 204 = 142 PASS / 0 FAIL / 62 SKIP.
Tier-2 full sweep run to completion: TOTAL 10815 PASS 9419 FAIL 100 SKIP 1296.
Failures are outside P13 (unclassified selfhost `@link` native legs, std/num
AX_IO_WRITE_FAILED, windows-named std tests, bootstrap/obj-link ids); detail and
proposed child tasks in `T313-report.md`. Gate remains BLOCKED on "full suite
green"; no bar lowered.

## Round 2 update (2026-12-29, HEAD 68ca94f2)

All round-1 child tasks done (T651u/w/x, T442a/b, T799x, T651v, T533b).
Conformance P13 again 204 = 142 PASS / 0 FAIL / 62 SKIP, WEAK-NATIVE 0,
fixed-point O1 `285749c8…`, memgate small PASS 5/5, reqcov strict gaps 0,
archcheck 511 files 0 violations. Tier-2 full sweep: TOTAL 10815 PASS 9442
FAIL 11 SKIP 1362 (down from 100 FAIL). Remaining 9 new ids outside P13
paths: std_reach + panic_hook_slot x2 (`@link`/DLL unsupported on Linux,
classification), tls_clobber opcode_semantics build failure, handle_tables
x4 (stdout diff + native segfault, real diagnosis needed), long_paths
env_name stdout diff x3 legs. harness_check: 3 problems (done task files
T442b/T651w/T651x lack `## Acceptance` heading). Gate remains BLOCKED on
"full suite green" + harness exit 0; no bar lowered.

## Round 3 (2026-12-29, HEAD e4aa27a4)

Gate xanh toàn bộ trên Linux: conformance 204 = 142 PASS / 0 FAIL / 62 SKIP,
Tier-2 full sweep 10815 = 9450 PASS / 0 FAIL / 1365 SKIP (BASELINE OK),
memgate PASS 5 workload, reqcov strict gaps 0, HARNESS OK, archcheck 511
file 0 vi phạm, fixed-point O1 `2031c8da1d37fe8e…`. Các leg native Windows
vẫn chờ CI hosted subset làm chứng minh cuối.
