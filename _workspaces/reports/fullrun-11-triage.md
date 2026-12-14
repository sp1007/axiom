# Fullrun-11 Triage Report

## Tóm tắt
Đợt quét định kỳ `fullrun-11` (HEAD `5461af07`, 3999 test IDs / 8430 legs) phát hiện đúng **2 nguyên nhân gốc** (gây lỗi 3 test ID ngoài baseline; thêm 1 test perf `build_scaling.test` chỉ quá tải nhất thời dưới `-j 2` và đã PASS khi chạy độc lập):

1. **`tests/conformance/stress/e003.ax` (lỗi test cũ trước NLL, bộc lộ sau `T514o`)**: Test này khai báo `let b = Buffer { x: 1 };` (thiếu `mut`) và dùng xong `v` ở `read(v);` dòng 8 trước khi gọi `mutate(mut_view(b));` ở dòng 9. Theo `SPEC-11 AXS-CAP-009` mà `T514o` (`5f547ef3`) đã thực thi chuẩn, `v` đã hết phạm vi sống ở dòng 8 nên dòng 9 không có xung đột `AX_CAP_CONFLICT_MUT`; trình biên dịch đi tiếp tới `verify_mir_cap` và bắt đúng lỗi `mut_view(b)` trên biến bất biến (`AX_VERIFY_TYPE_MISMATCH`). Không phải lỗi compiler — cần sửa `e003.ax` dùng `let mut b` và đặt `read(v)` sau `mutate(mut_view(b))`.
2. **`tests/run/concurrency/disjoint/disjoint_struct_fields_and_slices.ax` và lỗi dây chuyền `tests/link/dll/gnu_ld_run.test` (lỗi compiler do `T514n`)**: Trong `compiler/own/init.ax`, `rv_type_has_mut_view_container` đánh dấu *mọi* closure (`TY_CLOSURE`) capture `mut_view<C>` (ở đây là hai closure 0 tham số `|| -> i32` capture `mut_view(s_lo)` và `mut_view(s_hi)` truyền vào `par_join`) là đích ghi ngược `CAP_PLACE_WB_DST`, bất kể chữ ký closure không nhận tham số chứa view và không trả về `mut_view<C>`. Hệ quả là `cap_fast_apply_writeback` ghi ngược capability của `s_hi` vào `s_lo` và báo sai `AX_CAP_OUTLIVES_OWNER`. Cần thu hẹp nhánh `TY_CLOSURE` trong `rv_type_has_mut_view_container` mà vẫn giữ trọn tính đúng đắn (soundness) của ADR-0059 A4 (kể cả closure nhận tham số view hoặc closure 0 tham số trả về `mut_view<C>`).

Đã tạo 1 task P0 duy nhất **`T514r`** (`priority: 0`, giao `axiom-semantics`, `model: opus`) để sửa dứt điểm cả 2 nguyên nhân gốc và bổ sung test hồi quy.

## Root Cause Analysis

### 1. `tests/conformance/stress/e003.ax` — Stale pre-NLL test (exposed by `T514o`, `5f547ef3`)
- **Symptom**: `missing diagnostics: ERROR AX_CAP_CONFLICT_MUT at line 9 | unexpected diagnostics: ERROR AX_VERIFY_TYPE_MISMATCH at line 9` (`mutable borrow of immutable local in MIR`).
- **Mechanism**:
  - `tests/conformance/stress/e003.ax` (written in `T052`) has:
    ```axiom
    let b = Buffer { x: 1 };
    let v = view(b);
    read(v);
    mutate(mut_view(b)); //~ ERROR AX_CAP_CONFLICT_MUT
    ```
  - Before `T514o`, `cap_fast_check_conflict` did not check liveness for non-returned views, so `v` stayed lexically active at line 9, emitting `AX_CAP_CONFLICT_MUT` and halting before `verify_mir_cap` ran.
  - `T514o` (`5f547ef3`) implemented `SPEC-11 AXS-CAP-009` last-use liveness (`cap_holder_is_live_for_conflict` in `compiler/own/cap.ax:1730–1754`). Because `v` is used on line 8 (`read(v)`) and never used again, `v` is dead at line 9 — no `AX_CAP_CONFLICT_MUT` occurs. Execution therefore reaches `verify_mir_cap` (`compiler/verify/verifier.ax:4717–4729`), which rejects `&mut b` on immutable `let b` with `AX_VERIFY_TYPE_MISMATCH`.
- **Classification**: Test bug (stale pre-NLL test missing `mut` and ending `v`'s live range before the conflicting borrow). Not a compiler regression.
- **Resolution (in `T514r`)**: Update `tests/conformance/stress/e003.ax` to declare `let mut b = Buffer { x: 1 };` and call `read(v);` after `mutate(mut_view(b)); //~ ERROR AX_CAP_CONFLICT_MUT`.

### 2. `tests/run/concurrency/disjoint/disjoint_struct_fields_and_slices.ax` & `tests/link/dll/gnu_ld_run.test` — Compiler regression in `T514n` (`d88d49d9`)
- **Symptom**: `error[AX_CAP_OUTLIVES_OWNER]: active view outlives its originating owner place` at lines 62 and 73 (`let r4 = par_join(...)` and `let r5 = par_join(...)`), failing all 3 legs (`interp`, `native`, `native-O1`) and causing `tests/link/dll/gnu_ld_run.test` to fail 1/1361 tests.
- **Mechanism**:
  - Lines 60–65 (and 71–76) declare `let mut s_lo = ms0[0..2]; let mut s_hi = ms0[2..4];` (locals of type `mut_view<[i32]>`, with `s_lo` having a lower local index than `s_hi`) and pass two 0-argument closures `|| -> i32 { s_lo[0] = ... }` and `|| -> i32 { s_hi[0] = ... }` to `par_join(left, right)`.
  - Because `s_lo` and `s_hi` are `let mut`, the closures capture `mut_view(s_lo)` and `mut_view(s_hi)` (type `mut_view<mut_view<[i32]>>`).
  - `rv_type_has_mut_view_container` (`compiler/own/init.ax:1764–1776`, added in `T514n`) returns `true` for any `TY_CLOSURE` whose captured environment contains a `mut_view<C>`, regardless of the closure's `param_types` or `ret_type`.
  - `own_mark_returned_view_calls` (`compiler/own/init.ax:2306–2346`) therefore annotates both `left` and `right` at the `par_join` call with `CAP_PLACE_WB_DST | CAP_PLACE_WB_SRC`.
  - `cap_fast_apply_writeback` (`compiler/own/cap.ax:2315–2420`) writes `right`'s capability (`s_hi`) onto `left`'s captured `s_lo`, and `cap_store_outlives(s_lo, s_hi)` fires `AX_CAP_OUTLIVES_OWNER` because `s_lo < s_hi`.
- **Classification**: Genuine compiler false positive in `T514n` (`compiler/own/init.ax`).
- **Resolution (in `T514r`)**: In `rv_type_has_mut_view_container` (`compiler/own/init.ax:1764–1776`), a `TY_CLOSURE` whose captured environment contains a `mut_view<C>` is a write-back destination (`CAP_PLACE_WB_DST`) only when its signature can actually transfer a view into that captured container: either some parameter in `param_types` contains a view (`rv_type_has_view_ext(..., false, true, ...)` or `TY_PARAM`), or `ret_type` satisfies `rv_type_has_mut_view_container` (or is `TY_PARAM`). `rv_type_has_view_ext` for `TY_CLOSURE` remains unchanged so closures capturing views stay `CAP_PLACE_WB_SRC` (e.g. `vec_push(mut_view(v), f)`).

## Action Taken
- Created P0 task **`T514r`** (`_workspaces/tasks/todo/T514r-fullrun11-p0-closure-wb-dst-and-e003.md`), `priority: 0`, `owner: axiom-semantics`, `model: opus`, covering both root causes and all 3 failing test IDs (`conformance/stress/e003.ax`, `run/concurrency/disjoint/disjoint_struct_fields_and_slices.ax`, `link/dll/gnu_ld_run.test`) plus targeted soundness regression tests.
- Left all compiler/test sources and uncommitted `T562` files untouched.

## Files changed
- _workspaces/tasks/todo/T514r-fullrun11-p0-closure-wb-dst-and-e003.md
- _workspaces/reports/fullrun-11-triage.md
