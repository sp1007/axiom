# unblock-T563 — expand T563 paths for MIR Yield, selfhost generators & clean parked T557 artifact

## Tóm tắt
**Vòng 2 (Cycle 2):** Sau khi T563 triển khai xong `compiler/mir/gen_lower.ax` và nối `MIR_TERM_YIELD` vào pipeline MIR, bản dựng Stage 1 trong `build-snap-T563/` bị chặn bởi hai vấn đề ngoài `paths:` của T563:
1. Module mới `compiler.mir.gen_lower` (được re-export từ `compiler/mir/mod.ax`) chưa có trong các script sinh bundle selfhost (`tests/selfhost/driver/gen_driver_tests.py`, `tests/selfhost/interp_opt/gen_interp_opt_tests.py` và 8 script `tests/selfhost/*/gen_*_tests.py` khác cùng nạp `compiler.mir` / `compiler.mir.async_lower`).
2. File untracked cũ từ T557 là `compiler/interp/exec/reflect.ax` còn nằm trong cây làm việc chính dưới `compiler/interp/`, nên `taskctl.py snapshot T563` chép vào `build-snap-T563/` và `bundle_common.py` tự động gộp vào `axiomc_bundle.ax`, gây lỗi `AX_NAME_UNRESOLVED_IMPORT` cho `AX_REFLECT_*`.

Quyết định vòng 2:
- Mở rộng `paths:` của T563 thêm đủ toàn bộ 10 script `tests/selfhost/{backend,driver,drop,interp,interp_opt,lir,mir,opt,own_mir_verify,verify}/gen_*_tests.py` có tham chiếu `compiler.mir` / `compiler.mir.async_lower` (đảm bảo không còn thiếu file nào ở bất kỳ selfhost bundle nào, và không chồng lấn với `T783` đang chạy).
- Di chuyển an toàn file untracked `compiler/interp/exec/reflect.ax` sang `_workspaces/parked/T557-wip/compiler/interp/exec/reflect.ax` và xóa thư mục rỗng `compiler/interp/exec/` (không xóa mất mã WIP của T557, không đụng vào `compiler/types/check/reflect.ax` nằm trong `locks:` của `T783`).
- Mở khóa T563 về `todo` sau khi kiểm tra `lint`, `validate` và `harness_check` đều đạt.

*(Vòng 1 trước đó đã mở rộng `paths:` của T563 thêm `compiler/mir/{mir,builder,mod,drop}.ax`, `compiler/own_mir_verify/session.ax`, `compiler/own/{init,cap}.ax` để nối `MIR_TERM_YIELD` và `mir_lower_gen_body`.)*

## Decision

### Cycle 2 (2026-12-20)
Classification: TYPE A (task path-declaration gap for selfhost bundle generators + untracked stale WIP file from parked T557 in `compiler/interp/`). No spec ambiguity, no ADR needed.

Audit of all references to `compiler.mir.async_lower` and `compiler.mir` across `tests/selfhost/` and `tools/`:
- Exactly 10 selfhost generator scripts include `compiler.mir` (`compiler/mir/mod.ax`) alongside `compiler.mir.async_lower`:
  1. `tests/selfhost/backend/gen_backend_tests.py`
  2. `tests/selfhost/driver/gen_driver_tests.py`
  3. `tests/selfhost/drop/gen_drop_tests.py`
  4. `tests/selfhost/interp/gen_interp_tests.py`
  5. `tests/selfhost/interp_opt/gen_interp_opt_tests.py`
  6. `tests/selfhost/lir/gen_lir_tests.py`
  7. `tests/selfhost/mir/gen_mir_tests.py`
  8. `tests/selfhost/opt/gen_opt_tests.py`
  9. `tests/selfhost/own_mir_verify/gen_own_mir_verify_tests.py`
  10. `tests/selfhost/verify/gen_verify_tests.py`
- `tests/selfhost/abi/gen_abi_tests.py` only includes `compiler.mir.mir` (not `compiler.mir`). `tests/selfhost/bundle_common.py`'s `FULL_MODULE_ORDER` does not list `async_lower`. No other `tools/` or `tests/` manifest lists `compiler.mir.async_lower`.
- Adding all 10 generator scripts to T563's `paths:` ensures zero remaining path gaps across both the compiler self-build (`gen_driver_tests.py`, `gen_interp_opt_tests.py`) and every selfhost test bundle (`bundles_current.test`).

Workspace hygiene (parked T557):
- Relocated untracked `compiler/interp/exec/reflect.ax` to `_workspaces/parked/T557-wip/compiler/interp/exec/reflect.ax` and removed the empty `compiler/interp/exec/` directory.
- Left `compiler/types/check/reflect.ax` untouched because `compiler/types` is locked by concurrent `doing` task `T783`.

Conflict check:
- Concurrent `doing` task `T783` owns `paths: [compiler/driver/pipeline.ax, compiler/README.md, compiler/hir/hir.ax, compiler/hir/lower.ax, compiler/resolve/symtab.ax, compiler/types/types.ax, tests/perf/memory]` and `locks: [compiler/driver/stages, compiler/syntax, compiler/hir, compiler/resolve, compiler/types, compiler/kernel, tests/perf/memory]`. Zero overlap with T563's expanded `paths:`.
- No requirements changed (`covers:` preserved); `docs/` untouched; T224 stays deferred.

Checks (Cycle 2):
- `python .claude/skills/axiom-tasks/scripts/taskctl.py lint _workspaces/tasks/todo/T563-e14-3-generator-mir-state-machine-drop-oracle.md` -> `OK`
- `python .claude/skills/axiom-tasks/scripts/taskctl.py unblock T563` -> `unblocked T563`
- `python .claude/skills/axiom-tasks/scripts/taskctl.py validate` -> `OK (900 tasks)`
- `python .claude/skills/axiom-tasks/scripts/harness_check.py` -> `HARNESS OK`

### Cycle 1 (summary)
- Expanded T563 `paths:` with `compiler/mir/mir.ax`, `compiler/mir/builder.ax`, `compiler/mir/mod.ax`, `compiler/mir/drop.ax`, `compiler/own_mir_verify/session.ax`, `compiler/own/init.ax`, `compiler/own/cap.ax`, and updated `## Scope` accordingly.

## Files changed
- _workspaces/tasks/todo/T563-e14-3-generator-mir-state-machine-drop-oracle.md
- _workspaces/reports/unblock-T563.md
