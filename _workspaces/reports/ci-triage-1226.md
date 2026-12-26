# CI Triage 2026-12-26 — 14 red `opt` / `perf` probe tests (`AX_NAME_UNRESOLVED: rfl_buf_new`)

## Tóm tắt
14 bài test probe (`opt/optir_verify_bounds/*` và `run/opt_*`, `run/perf_contract`) trên GitHub Actions CI (`main`, các lượt chạy `51896870763` và `51905231751`) đều hỏng vì cùng một nguyên nhân gốc: `T558q` (`0980b038`) và `T558i` (`2e413504`) đã thêm `use compiler.types.check.reflect.rfl_buf_new` vào `compiler/own/{cap,init,unsafe}.ax`, trong khi các bài test probe này lắp ráp bundle qua `tests/selfhost/bundle_common.py:assemble_compiler_modules` dùng danh sách `got.CORE_MODULES` (có `compiler.own.cap` nhưng không có `compiler.types.typeck`, nên thiếu cả `compiler.types.layout` và `compiler.types.check.reflect`).

Giải pháp gọn và sạch nhất là tự động chèn `compiler.types.layout` và `compiler.types.check.reflect` (khi chưa có) trong `tests/selfhost/bundle_common.py:assemble_compiler_modules` mỗi khi danh sách module chứa `compiler.own.{cap,init,unsafe,unsafe_ck}` — tương tự cơ chế `_expand_split_submodules` sẵn có. Cách này sửa triệt để cả 14 bài test CI lẫn các generator khác dùng `compiler.own.cap` mà không cần sửa `compiler/` hay `tests/selfhost/opt/`, và đặc biệt **không chồng lấn `paths:`** với bất kỳ task nào đang chạy (`T558l`, `T651n`, `T799d`), nên task sửa lỗi `T558t` (`priority: 0`, `sonnet/sonnet`) có thể chạy ngay lập tức.

## Root cause & bundle assembly trace
- Failing CI tests (all 14):
  - `opt/optir_verify_bounds/{optir_verify_bounds,qa_verify_bounds_extra,strict_probe_lto,strict_probe_passmgr,strict_probe_pgo_gc}.test`
  - `run/opt_alias/opt_alias_engine.test`
  - `run/opt_escape/opt_escape_engine.test`
  - `run/opt_loop_vec/opt_loop_vec_engine.test`
  - `run/opt_lto/opt_lto_engine.test`
  - `run/opt_passmgr/passmgr_verify_each.test`
  - `run/opt_pgo_gc/opt_pgo_gc_engine.test`
  - `run/opt_scalar/opt_scalar_engine.test`
  - `run/opt_slp_vec/opt_slp_vec_engine.test`
  - `run/perf_contract/perf_contract_engine.test`
- Every one of these 14 tests calls `bc.assemble_compiler_modules(got.CORE_MODULES + ...)` (directly or via `tests/run/opt_alias/qa_t545_strict_interp.py` / `optir_verify_bounds_oracle.py`).
- `got.CORE_MODULES` (`tests/selfhost/opt/gen_opt_tests.py`) includes `compiler.own.cap`, `compiler.types.types`, `compiler.hir.hir`, `compiler.syntax.ast`, `compiler.kernel.interner`, `compiler.kernel.id`, but omits `compiler.types.typeck` (so `_expand_split_submodules` never adds `compiler.types.check.reflect`) and omits `compiler.types.layout` (imported by `compiler/types/check/reflect.ax` for `type_field_offset`).
- `compiler/types/layout.ax` depends only on `std.core.host.{heap_alloc,heap_free}`, `compiler.kernel.id`, and `compiler.types.types` (all already present in every bundle containing `compiler.own.*`).

## Options considered & decision
1. **Edit `tests/selfhost/opt/gen_opt_tests.py` (`CORE_MODULES`):** Overlaps `T799d` (`paths:` includes `tests/selfhost/opt`), so it would be blocked until `T799d` finishes, and would leave `tests/selfhost/verify/gen_verify_tests.py` (`CORE_MODULES`) unfixed.
2. **Auto-include `compiler.types.layout` + `compiler.types.check.reflect` in `tests/selfhost/bundle_common.py:assemble_compiler_modules` (chosen):**
   - Fixes all 14 CI probe tests plus `tests/selfhost/verify/gen_verify_tests.py` and any future partial bundle containing `compiler.own.{cap,init,unsafe}`.
   - Zero `paths:` overlap with `T558l` (`compiler/own`, `compiler/diag`, ...), `T651n` (`compiler/driver/pipeline.ax`, ...), or `T799d` (`tests/selfhost/opt`, `tests/opt/optir_verify_bounds`, `tests/run/opt_alias`, ...).
   - Preserves `T443` duplicate-module rejection because `find_duplicate_modules` runs before auto-expansion, and checks normalized `existing` before inserting so full bundles (`compiler.types.typeck` / `tests/selfhost/interp/gen_interp_tests.py`) emit no duplicates.

## Task filed
- `T558t` (`priority: 0`, `model: sonnet`, `gate_model: sonnet`, `phase: P14-comptime-2-0-reflection-genera`) in `_workspaces/tasks/todo/T558t-e14-2-bundle-common-own-reflect-dep.md` (suffix of `T558`, since `T550`–`T599` has no free base id and `T558a`–`T558s` are taken).

## Files changed
- _workspaces/tasks/todo/T558t-e14-2-bundle-common-own-reflect-dep.md
