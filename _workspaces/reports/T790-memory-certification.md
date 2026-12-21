# Memory budget certification — milestone M2 (ADR-0064 D2, SPEC-76 AXS-MEM-002, REQ-OWNER-012)

Date: 2026-12-21. Compiler: axiomc2 `-O1` at HEAD `980bcf97`, sha256 `09a8467bbda23e8b…`, 12,637,184 bytes, fixed point
stage 2 == stage 3. **Result: all budgets B1–B7 met; M2 is active in `caps.json`.**

Two reservations: the machine was not idle (see "Machine state"), and one of the three B6 wall-time pairs was above
2 × (2.11 ×); the B6 wall verdict rests on the medians (1.82 ×).

## Tóm tắt

- **Đạt toàn bộ ngân sách bộ nhớ cuối (M2)**, mỗi phép đo chạy 3 lần. Kể cả lần đo xấu nhất, bộ nhớ vẫn dưới trần.
- axiomc tự biên dịch: **khoảng 5,1 GB → 910 MB** (trần 1 GB); với `--low-memory`: **307 MB** (trần 512 MB).
- Hello world 11,5 MB (trần 32); `json_fmt` 38,8 MB (trần 64); chương trình 5,9k dòng 59 MB (trước 438 MB, trần 128);
  chương trình 10k dòng 60,5 MB (trần 192); link ảnh 300 MB: 325 MB (trần 372).
- So với gcc/clang đo lại trên cùng máy (tệp C 12,8k dòng: 65–86 MB), axiomc nay cùng cỡ về số tuyệt đối, nhưng tính
  theo dòng mã vẫn tốn hơn (khoảng 10 KB/dòng so với 5–7 KB/dòng). Hai bên biên dịch mã khác nhau nên chỉ so sánh gần đúng.
- **Điểm cần lưu ý:** (1) máy không rảnh hoàn toàn vì gate T558 chạy song song; bộ nhớ hầu như không đổi giữa các lần
  đo, nhưng thời gian thì dao động nhiều. (2) `--low-memory` chậm hơn mặc định 1,82 lần theo trung vị (trần 2 lần), nhưng
  một trong ba cặp đo là 2,11 lần; nên đo lại khi máy rảnh. (3) Tự biên dịch mặc định chỉ còn dư khoảng 11 % so với trần.
- Cổng hồi quy đã chuyển sang trần M2 và mốc so sánh của phép tự biên dịch hạ từ 1528,6 xuống 910,1 MB.

## Results

RSS = max(peak working set, peak commit), 1 MB = 1,048,576 bytes; `-j 1`; n = 3 for every row. "Worst" is the
highest of the three runs. Raw rows: `tests/perf/memory/m2_certification.csv`.

| Id | Workload | Before | RSS median | Spread (min–max) | M2 cap | Worst / cap | Verdict |
|---|---|---|---|---|---|---|---|
| B1 | hello, -O0 | 24.1 | 11.3 | 11.3–11.3 | 32 | 35 % | PASS |
| B1 | hello, -O1 | not measured | 11.5 | 11.5–11.5 | 32 | 36 % | PASS |
| B2 | `examples/json_fmt` -O1 | 72.3 | 38.8 | 38.7–38.8 | 64 | 61 % | PASS |
| B3 | `intrinsic_ops.ax` (5,892 lines) -O1 | 438 | 59.0 | 59.0–59.0 | 128 | 46 % | PASS |
| B4 | `gen_large` 10,000 lines -O1 | not measured | 60.5 | 60.5–60.6 | 192 | 32 % | PASS |
| B5 | axiomc self-build -O1 | 5.11–5.15 GB | 909.6 | 909.5–909.7 | 1024 | 89 % | PASS |
| B6 | self-build `--low-memory`, memory | no such mode | 307.1 | 307.1–307.1 | 512 | 60 % | PASS |
| B7 | streaming link, 300 MiB section | 1562.3 | 325.3 | 325.3–325.3 | 372 | 87 % | PASS |

"Before" is the ADR-0064 table of 2026-12-17, except B7, which is the pre-streaming figure of the T786 report.
The build log gives three further B5 samples from byte-identical compilers: 909.5, 910.1 and 906.4 MB.
The B7 cap is 300 MiB + 64 MiB + 8 MiB; the 8 MiB for symbol/relocation tables and the driver is the allowance chosen
in `tests/link/large_image`. 325.3 MB is also below 364 MB, i.e. the cap without that allowance.
B6 counts the parent and its per-unit child processes together (simultaneous job peak).

### B6 wall time (cap: 2 × default)

| Pair | Default s | `--low-memory` s | Ratio | Machine busy, default / low-memory |
|---|---|---|---|---|
| 1 | 548.31 | 1158.33 | **2.11** | 48 % / 56 % |
| 2 | 444.51 | 778.76 | 1.75 | 42 % / 45 % |
| 3 | 468.00 | 852.78 | 1.82 | 42 % / 49 % |
| Median of each column | 468.00 | 852.78 | **1.82** — PASS | |

The task asks for medians, and the script fixed the median rule before the data existed. Pair 1 coincided with the
highest machine load among the self-build runs; that is a plausible cause, not a proven one. The T789 figures (1.97 × and 1.30 ×)
show the same scatter. The memory result has a wide margin; the wall-time result does not.

### GCC / clang on the same machine

Reference TU of the ADR, regenerated: `bootstrap/axiom0/src/types/typeck.c`, preprocessed, 12,794 lines (same count).

| Compiler | 2026-12-17 | Now, median (min–max) | KB per line |
|---|---|---|---|
| GCC 16.1.0 `cc1 -O1` | 65.4 | 65.3 (65.0–65.3) | 5.2 |
| GCC 16.1.0 `cc1 -O2` | 86.6 | 85.7 (85.6–86.1) | 6.9 |
| clang 22.1.4 `-O1 -c` | 72.5 | 71.6 (71.6–71.8) | 5.7 |
| axiomc `-O1`, B3 (5,892 lines) | 438 | 59.0 (59.0–59.0) | 10.3 |

The C numbers reproduce the earlier ones within about 1 %, so the method is comparable with the ADR. axiomc and the C
compilers compile different programs in different languages, so the per-line column is only an order of magnitude.

## Machine state

Windows 11 Pro 26100, 8 logical CPUs, 16 GB RAM. The task asked for no other compile running; **this was not met**. The
T558 gate ran in its own snapshot throughout, so 0–2 foreign `axiomc2.exe` processes were seen at the start of each run
(column `other_heavy`). Free RAM at the start of a run was 5.8–7.9 GB. Our own measurements never overlapped.

- Memory: spread is at most 0.2 MB for B1–B7, and the deterministic byte counters are identical in all runs, so load
  is not visible in the memory results.
- Time: clearly affected (B6 ranged from 779 to 1158 s). Wall times here are not a performance reference.

## Ratchet

- `caps.json`: `active` M1 → M2. `memgate --corpus full`: PASS, 7 workloads.
- `baseline.json`: only `b5_selfbuild_O1` changed, 1528.6 → 910.1 MB. Nothing was raised.
- The new cap is effective: a simulated +13 % RSS (inside the 15 % ratchet) fails B5 at 1028.4 > 1024 under M2 and passes
  under M1.
- Informational: axiom0 → axiomc1 is at 4237.0 MB of its 4608 MB cap, +5.5 % over its baseline.
- B6 is not covered by an automatic gate; see the follow-up in `T790-report.md`. B7 is covered by `tests/link/large_image`.

## Reproduce

In a snapshot: `python tools/build_axiomc.py --stage 3 --out build`, then
`python tests/perf/memory/certify.py --build-dir build --csv out.csv --runs 3` (about 75 minutes).
`--summary-only --csv tests/perf/memory/m2_certification.csv` prints the verdict table from the recorded data.
