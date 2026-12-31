# Full run 19 (tier 2, complete suite, `--no-cache`, `-j 2`) on 17024594

## Tóm tắt
Chạy đủ 11.159 lượt test kể cả `tests/selfhost`: 11.122 đạt, 2 hỏng, 35 bỏ qua. Không có lỗi sinh mã sai và không lỗi nào do 8 task vừa duyệt. Một test giữ kỳ vọng cũ từ T588 (đã sửa), một
test chập chờn có từ trước (T799y). Phép đo bộ nhớ trượt một mục: dựng stage 1 bằng axiom0 cần 3,9 GB (T799z). Vì vậy đợt quét được ghi là có lỗi, không phải sạch.

## Result
- `TOTAL 11159 PASS 11122 FAIL 2 SKIP 35 XFAIL 0`, 15:38 to 17:14, Windows, compiler a93025160d855f73, FIXED-POINT OK. The suite ran in 16 parts (`--id-file`), each compared with the baseline list.
- WEAK-NATIVE 128 (tests whose native result shows little).
- memgate: 7 of 8 workloads pass, `b6_selfbuild_low_memory` included; `b5_axiom0_stage1` fails.

## Failures
1. `conformance/p15/e15_3_loops_bce/e15_3_loops_bce_oracle.test`: STALE TEST since T588 (08daac32; its parent passes, it fails, bisected). The probe said that the discriminant read of function 16 cannot
   leave the loop as built, because `match p.f` used to copy first. T588 reads the place itself and nothing in that loop writes it, so the move is right. The three functions where it must not move (17 to 19)
   are still refused. Expectation corrected in the commit of this report; the test passes. The per-task gates and CI do not run this test, so it stayed unseen since T588.
2. `perf/memory/std_index_release/std_index_release.test`: UNSTABLE, not new. Equal builds differ by about 13 arena bytes, also with the compiler of c049df06. T799y.
3. `b5_axiom0_stage1` 3931 MB, limit 3634 MB: grew with the compiler sources over many tasks. T799z.

## CI
`main` at 5318753b is green (run 52931154645). It was red once at 76567284, whose product sources equal the green c049df06; that cause is not known. Failed tests are named in the annotations now.
