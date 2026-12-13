# CI P0 Triage Report — `T514q`

## Tóm tắt
Đợt kiểm định GitHub Actions trên `main` (run `49120445882` tại commit `526bed6b`) đã qua bootstrap, fixed-point và sinh bundle, nhưng thất bại ở Bước 11 (`python tools/ci_hosted.py`: 12 FAIL = 4 tệp test `.ax` × 3 chế độ) cùng 3 lỗi liên quan ở HEAD (`opt_bce_engine.test`, `e15_3_loops_bce_oracle.test`, `gnu_ld_run.test`). Kết quả phân tích từng vị trí lỗi cho thấy cả 5 tệp `.ax` đều vi phạm thật quy tắc `SPEC-11 AXS-CAP-011` vừa được thực thi ở `T514d`/`T514h` (đọc/ghi trực tiếp chủ sở hữu khi `mut_view` còn sống), hoàn toàn không phải dương tính giả của trình biên dịch; ngoài ra `gnu_ld_run_oracle.py` thiếu bộ lọc bỏ qua các bài kiểm thử `--profile freestanding` (`@entry _start()`). Đã tạo một task sửa lỗi P0 duy nhất `T514q` (`priority: 0`, `model: sonnet`) để cập nhật tối thiểu 5 tệp `.ax` và 2 script oracle, giữ nguyên toàn bộ assertion và đưa CI về xanh ngay lập tức.

## Root-Cause Triage

| # | File & Location | Diagnostic / Failure | Classification | Minimal Fix |
|---|---|---|---|---|
| 1 | `tests/conformance/p12/e12_3_simd_vectors/tensor_and_matrix_views.ax:77:12` | `AX_CAP_CONFLICT_READ` (`assert(mbuf[0] == 99)`) | **Illegal test site (AXS-CAP-011)** — `mv` holds `mut_view(mbuf)` and is used again on lines 79-80 (`mv.init_strided(...)`). | Move `assert(mbuf[0] == 99)` to immediately after line 80 (after `mv`'s last use). |
| 2 | `tests/conformance/p13/e13_2_volatile_mmio_layout/mmio_wrappers_and_bitfields.ax:85:24` | `AX_CAP_CONFLICT_MUT` (`bank.tx_byte.val = 0x42u8;`) | **Illegal test site (AXS-CAP-011)** — `txmv = mut_view(bank.tx_byte)` is still live until line 87 (`txmv.as_mut_ptr()`). | Assert `*(txmv.as_mut_ptr() as *const u8) == 0x41u8` first, then assign `bank.tx_byte.val = 0x42u8` and verify via a fresh `mut_view(bank.tx_byte).as_mut_ptr()`. |
| 3 | `tests/run/eval_order_operand_snapshot/qa_adversarial_nested_and_closures.ax:83:5` | `AX_CAP_CONFLICT_READ` (`print_int(cx);`) | **Illegal test site (AXS-CAP-011)** — `tup` holds closure capturing `mut_view(cx)` and stays live across line 83 because `tup.0` is read again at line 135. | Bind `let tup0 = tup.0;` right after `(tup.1)();` and use `tup0` at lines 81 & 135 so `tup`'s borrow ends before `print_int(cx)`. |
| 4 | `tests/run/opt_bce/qa_round1_soundness_regressions.ax:159:13`, `tests/conformance/p15/e15_3_loops_bce/scev_bce_and_range_elimination.ax:344:13`, `tests/run/opt_bce/opt_bce_oracle.py:669` | `AX_CAP_CONFLICT_MUT` (`a = Pair { x: 99, y: 99 };`) | **Illegal test site (AXS-CAP-011)** — `mv: mut_view<Pair>` aliases `a` or `b` across `a = Pair { x: 99, y: 99 };` inside the loop. | Derive `mv` via `unsafe` raw pointer `address_of_mut(a)`/`address_of_mut(b)` (matching `bug_loops_agg_clobber_raw` at `opt_bce_oracle.py:675-693`), preserving exact optimizer aliasing test & return values. |
| 5 | `tests/link/dll/gnu_ld_run_oracle.py:422-441` | `undefined reference to 'main'` on `tests/run/simd/fma_fallback/freestanding_*.ax` | **Test harness filter bug** — links `--profile freestanding` `@entry _start()` tests against `axiom_rt.obj`. | Skip tests with `--profile freestanding` / `--profile=freestanding` in `t.flags`. |

## Task Created
- `T514q` (`priority: 0`, `owner: axiom-semantics`, `model: sonnet`, `gate_model: sonnet`, `depends: [T514h]`) under `_workspaces/tasks/todo/T514q-ci-fix-ax-cap-011-tests-and-gnu-ld-freestanding.md`.
- Zero overlap with currently running tasks (`T472b`, `T514o`).

## Files changed
- _workspaces/tasks/todo/T514q-ci-fix-ax-cap-011-tests-and-gnu-ld-freestanding.md
- _workspaces/reports/ci-triage-p0.md
