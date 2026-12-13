# Unblock T514n — `tests/std/tensor_matrix/` sites rejected by ADR-0059 A4

## Tóm tắt

T514n (triển khai ADR-0059 A4 / SPEC-11 AXS-CAP-010 về lưu view qua đối số `mut_view`) biên dịch toàn bộ `compiler/` và `std/` với 0 lỗi và vượt qua 771/777 bài kiểm thử `tests/std/`, nhưng bị chặn bởi 2 vị trí test cũ nằm ngoài `paths:` của T514n:
1. `tests/std/tensor_matrix/soa_bundles.ax:94` (`AX_CAP_OUTLIVES_OWNER`): tái sử dụng biến `d3: Soa3MutView<f32, f32, f32>` khai báo ở dòng 61 (cho mục 2) để gọi `soa3_from_aos_f32(view(aos_in), mut_view(d3))` sau khi `aos_in` được khai báo ở dòng 86.
2. `tests/std/tensor_matrix/tensor_views.ax:70` (`AX_CAP_CONFLICT_MUT`): dòng 68 `flat.reshape_into_3d(mut_view(cube), ...)` thực sự gán `out.data = self.data` trong `std/simd/tensor.ax:1212`, nên theo quy tắc chỉ đọc chữ ký của ADR-0059 A4, `cube` giữ capability trên `flat` đến hết vòng đời `cube` (dòng 74); dòng 70 lại lấy `mut_view(flat)` khi `cube` còn sống.

Quyết định: **Giữ nguyên ADR-0059 A4** (không nới lỏng quy tắc, không viết ADR sửa đặc tả) và **thêm hai tệp test vào `paths:` của T514n** để chỉnh cục bộ thứ tự khai báo/kiểm tra cùng một commit với T514n, giữ nguyên 100% các `assert`. Đã bỏ chặn (`taskctl.py unblock T514n`) và vượt qua `lint`, `validate`, `harness_check.py`.

## Analysis of the two rejected sites

1. **`tests/std/tensor_matrix/soa_bundles.ax:94` — `AX_CAP_OUTLIVES_OWNER`**
   - Signature (`std/simd/tensor.ax:3136`):
     `pub fn soa3_from_aos_f32(src: view<[f32]>, dst: mut_view<Soa3MutView<f32, f32, f32>>) -> usize`
   - `Soa3MutView<f32, f32, f32>` contains view fields (`x`, `y`, `z: mut_view<[f32]>`).
   - Under ADR-0059 A4's signature-only rule, `d3` gains `view(aos_in)`'s capability as a weak update. Because `d3` was declared on line 61 (for section 2, `soa3_axpy_f32`) and reused in section 4 after `aos_in` was declared on line 86, `d3` outlives `aos_in` (`AX_CAP_OUTLIVES_OWNER`).
   - Declaring `aos_in` before `d3` (or constructing a fresh `Soa3MutView` over `dx`/`dy`/`dz` after `aos_in` for section 4) resolves the ordering artifact without altering any test coverage.

2. **`tests/std/tensor_matrix/tensor_views.ax:70` — `AX_CAP_CONFLICT_MUT`**
   - Signature & body (`std/simd/tensor.ax:1203–1217`):
     `pub fn reshape_into_3d(self: view<TensorView1D<T>>, out: mut_view<TensorView3D<T>>, new_shape: [3]usize) -> bool`
     literally executes `out.data = self.data;` (`TensorView3D<T>.data: view<[T]>`).
   - This is a genuine view-stored-through-`mut_view` call: any sound signature-only rule without lifetime annotations must root `out` (`cube`) in `self` (`view(flat)`).
   - On line 68, `flat.reshape_into_3d(mut_view(cube), [1usize, 2usize, 3usize])` makes `cube` hold `(_flat, READ)` through `cube`'s last use on line 74 (`let mut p = cube`). Line 70 (`assert(!tt.reshape_into_1d(mut_view(flat), [6usize]))`) immediately takes `mut_view(flat)` while `cube` is still live, legitimately triggering `AX_CAP_CONFLICT_MUT`.
   - Moving line 70 right after line 66 (before `cube` is created) or after line 78 (after `cube`/`p`'s last use) preserves the exact negative reshape test with zero loss of coverage.

## Options considered

- **(a) Keep ADR-0059 A4 unchanged and add the 2 test files to T514n's `paths:` (chosen).**
  - Both `compiler/` and `std/` compiled with 0 rejections; 771/777 `tests/std/` tests already pass.
  - `tensor_views.ax:70` is a genuine view-write-back site (`out.data = self.data`) where `cube` holds a `view` derived from `self: view<TensorView1D<i32>>`, so it cannot be exempted without weakening soundness.
  - Neither file is owned or locked by any other task on the board, so updating both atomically with T514n keeps every commit green.
- **(b) Refine ADR-0059 A4 with a type-directed mutability filter (e.g., `mut_view`-only containers ignore `view` arguments) — rejected.**
  - Does not resolve `tensor_views.ax:70` (both `self` and `TensorView3D.data` are `view`), so `tests/std/tensor_matrix/` still requires a test update.
  - Adds complexity to ADR-0059 A4 and `compiler/own` for a single reused test local in `soa_bundles.ax`, against the principle of preferring the simplest sound rule.

## Decision

Keep ADR-0059 A4 unchanged (no new ADR). Added `tests/std/tensor_matrix/soa_bundles.ax` and `tests/std/tensor_matrix/tensor_views.ax` to T514n's `paths:` and documented the exact local test adjustments in T514n's `## Scope`. Unblocked T514n (`status: todo`).

## Validation
- `python .claude/skills/axiom-tasks/scripts/taskctl.py unblock T514n ...` — OK
- `python .claude/skills/axiom-tasks/scripts/taskctl.py lint _workspaces/tasks/todo/T514n-e13-3-cap-views-stored-through-mut-view-args.md` — OK
- `python .claude/skills/axiom-tasks/scripts/taskctl.py validate` — OK
- `python .claude/skills/axiom-tasks/scripts/harness_check.py` — OK

## Files changed
- _workspaces/tasks/todo/T514n-e13-3-cap-views-stored-through-mut-view-args.md
- _workspaces/reports/unblock-T514n.md
