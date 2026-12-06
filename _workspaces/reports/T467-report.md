STATUS: COMPLETE round=0

# T467 — E12.3 — Data-oriented SoA, Matrix & `TensorView`/`TensorMutView` library over capabilities

## Summary
Implemented the zero-overhead capability-based tensor, matrix, and SoA standard library modules in pure Axiom (`std/simd/tensor.ax` and `std/simd/matrix.ax`) per `SPEC-42` (`AXS-SIMD-050..055`), along with comprehensive interpreter and UI capability-exclusivity tests under `tests/std/tensor_matrix/`.

- **`std/simd/tensor.ax`**:
  - Implemented `TensorView1D<T>`..`TensorView4D<T>` (`@derive(Copy)`, holding a single flat `data: view<[T]>`, `offset`, `shape: [R]usize`, `strides: [R]isize`) and `TensorMutView1D<T>`..`TensorMutView4D<T>` (move-only, holding `data: mut_view<[T]>`) with zero nested views (`ANUM-66..70`).
  - Construction-time bounds & layout validation (`init_contiguous`, `init_col_major`, `init_strided`), contiguity predicates (`is_row_major_contiguous`, `is_col_major_contiguous`, `is_inner_contiguous`), bounds-checked `get`/`set`/`fill`/`copy_from`/`copy_to_slice`, `O(1)` metadata transformations (`subview`, `transpose`, `permute_axes`, `reshape_contiguous`, `reshape_into_*d`), and read-only `broadcast_to` (`ANUM-71`).
  - `TensorMutView*` rejects zero strides on non-singleton axes and self-overlapping stride combinations (`ANUM-72`).
  - Implemented `Soa2View`/`Soa2MutView`, `Soa3View`/`Soa3MutView`, `Soa4View`/`Soa4MutView` bundles with equal-length validation, `chunks()`, lockstep `f32x4`/`f64x4` kernels (`soa3_length_sq_f32`, `soa3_length_sq_f64`, `soa3_axpy_f32`, `soa3_axpy_f64`), lane-strided `gather`/`scatter` AoS<->SoA transforms (`soa3_from_aos_f32`, `soa3_to_aos_f32`), and `soa_field_sum_f32`.
- **`std/simd/matrix.ax`**:
  - Implemented value-semantic `Vec2<T>`, `Vec3<T>`, `Vec4<T>`, `Mat2<T>`, `Mat3<T>`, `Mat4<T>` over `MatrixScalar` (`f32`, `f64`, `i32`, `i64`), SIMD `vec4_to_simd_*`/`vec4_from_simd_*` conversions, `Mat4` `mul_vec`/`mul_mat` accelerated via `f32x4`/`f64x4`/`i32x4`/`i64x4`, and `translation`/`scaling`/`rotation_x`/`rotation_y`/`rotation_z`.
  - Implemented dynamic `MatrixView<T>` (`@derive(Copy)`) and `MatrixMutView<T>` (move-only, rejecting overlapping strides) with `init_row_major`, `init_col_major`, `init_strided`, `submatrix`, `transpose`, `get`, `set`, `fill`.
  - Implemented pure-Axiom SIMD kernels `dot_f32`, `dot_f64`, `dot_ordered_f32`, `dot_ordered_f64`, `axpy_f32`, `axpy_f64`, `gemv_f32`, `gemv_f64`, and register-tiled `matmul_f32` (`4x8` over `f32x8`) / `matmul_f64` (`4x4` over `f64x4`) preserving exact `k = 0..K-1` accumulation order.
- **`std/simd/mod.ax`**: Unchanged (`tests/std/simd/gen_simd.py --check` passes).

## Verification (`impl`)
- `python tests/std/simd/gen_simd.py --check` -> `OK: std/simd/mod.ax is up to date (225488 bytes)`.
- `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal std/tensor_matrix std/simd` -> `TOTAL 31 PASS 11 FAIL 0 SKIP 20 XFAIL 0`, `WEAK-NATIVE 0`.
- `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal --smoke` -> `TOTAL 58 PASS 58 FAIL 0 SKIP 0 XFAIL 0`.
- `python tools/archcheck.py` -> `255 files scanned, 0 violations`.
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T467` -> `0 REFUSED` (exit 0).
- `python .claude/skills/axiom-tasks/scripts/harness_check.py` -> `HARNESS OK` (exit 0).

## Files changed
- `std/simd/tensor.ax`
- `std/simd/matrix.ax`
- `tests/std/tensor_matrix/tensor_views.ax`
- `tests/std/tensor_matrix/matrix_and_kernels.ax`
- `tests/std/tensor_matrix/soa_bundles.ax`
- `tests/std/tensor_matrix/panic_tensor_oob.ax`
- `tests/std/tensor_matrix/panic_matmul_dim.ax`
- `tests/std/tensor_matrix/err_cap_overlap.ax`
