# Unblock T798h

## Tóm tắt
**Vòng 2 (2027-01-02):** T798h bị chặn ở bước dựng stage-1 (`tools/build_axiomc.py --stage 3`) với lỗi `AX_NAME_UNRESOLVED_IMPORT: use compiler.opt.sroa.*` vì `axiomc_bundle.ax` và các bộ test selfhost được lắp ráp từ danh sách module tường minh trong 5 tệp sinh bundle chưa có trong `locks:` của T798h. Khi rà soát toàn bộ mã nguồn (`tests/`, `tools/`, `.claude/`) theo `compiler.opt.const_fold` / `compiler.opt.cfg_simp` / `compiler.opt.dce` / `compiler.opt.sroa`, đã xác định đủ:
- **5 tệp sinh bundle selfhost** liệt kê tường minh các submodule của `compiler.opt`: `tests/selfhost/driver/gen_driver_tests.py`, `tests/selfhost/bundle_common.py`, `tests/selfhost/backend/gen_backend_tests.py`, `tests/selfhost/interp_opt/gen_interp_opt_tests.py`, `tests/selfhost/opt/gen_opt_tests.py`.
- **7 kịch bản oracle tối ưu hóa** nối thêm `("compiler.opt.sroa", "compiler")` vào `got.CORE_MODULES` / `got.PIPELINE_MODULES` mà không loại trùng — nếu `gen_opt_tests.py` thêm `compiler.opt.sroa` vào danh sách gốc thì `tests/conformance/p15/t430_modlist_nodup/t430_modlist_nodup.py` và `bundle_common.assemble_compiler_modules()` sẽ báo lỗi trùng module (`ValueError: duplicate module(s) ['compiler.opt.sroa']`). Thêm luôn cả 7 tệp này vào `locks:` giúp T798h không vướng thêm vòng chặn nào nữa.

Đã xác nhận không có xung đột nào với 2 task đang chạy song song trong `doing/` (`T461d` trên `std/math` và `T564a` trên `std/iter`, `compiler/types/check`, `compiler/traits`, `compiler/mir/lower`). Đã bổ sung đúng 12 đường dẫn tệp cụ thể (không khóa thư mục `tests/selfhost`) vào `locks:` của `T798h`, chạy `taskctl.py unblock T798h`, và xác nhận `taskctl.py lint`, `taskctl.py validate` (`OK (1108 tasks)`) đạt; `harness_check.py` không phát sinh vấn đề mới (chỉ còn 2 lỗi tồn tại sẵn không liên quan ở `T559y`/`T559z`).

## Decision

### Cycle 2 — Selfhost bundle generators + optimizer oracle deduplication
**Type:** TYPE A/board scope adjustment (no semantic or spec change; ADR-0072 Wave 1a assigns `compiler/opt/sroa/mod.ax` connection to T798h).

**Audit findings:**
1. Grepping all `.py` files across `tests/`, `tools/`, and `.claude/` for `compiler.opt.(const_fold|dce|cfg_simp|sroa)` and `"compiler.opt"` confirmed the exact 5 selfhost generator/common files that explicitly enumerate shipped `compiler.opt` submodules (`tools/bootstrap.py` only lists the `"compiler.opt"` prefix in `STAGE1_STUB_ELIGIBLE`, which already covers `compiler.opt.sroa`).
2. Cross-checking consumers of `gen_opt_tests.CORE_MODULES` and `gen_opt_tests.PIPELINE_MODULES` caught 7 oracle scripts that unconditionally append `("compiler.opt.sroa", "compiler")` (unlike `opt_static_summary_alias_oracle.py` and `qa_opt_static_atomic_oracle.py`, which already skip modules present in the base list). Because `tests/selfhost/bundle_common.py:assemble_compiler_modules()` and `tests/conformance/p15/t430_modlist_nodup/t430_modlist_nodup.py` reject duplicate modules, all 7 oracle scripts need `("compiler.opt.sroa", "compiler")` removed from their extra-module lists when `gen_opt_tests.py` adds it to `CORE_MODULES`/`PIPELINE_MODULES`.
3. Zero overlap with active `doing/` tasks (`T461d`, `T564a`).

**Added to `locks:` of `T798h` (12 exact file paths):**
- `tests/selfhost/driver/gen_driver_tests.py`
- `tests/selfhost/bundle_common.py`
- `tests/selfhost/backend/gen_backend_tests.py`
- `tests/selfhost/interp_opt/gen_interp_opt_tests.py`
- `tests/selfhost/opt/gen_opt_tests.py`
- `tests/conformance/p15/e15_4_inline_specialize_devirt/e15_4_inline_specialize_devirt_oracle.py`
- `tests/conformance/p15/e15_6_lto_pgo_gc/e15_6_lto_pgo_gc_oracle.py`
- `tests/opt/inline_target_features/opt_inline_tf_oracle.py`
- `tests/opt2/opt2_sroa_inline_oracle.py`
- `tests/run/opt_ipa_devirt/opt_ipa_devirt_oracle.py`
- `tests/run/opt_lto/opt_lto_oracle.py`
- `tests/run/opt_pgo_gc/opt_pgo_gc_oracle.py`

### Cycle 1 (historical)
Added `compiler/driver/opts.ax`, `compiler/driver/pipeline.ax`, `tests/opt2/opt2_sroa_inline_probe.ax.in`, and `tests/conformance/p15/e15_4_inline_specialize_devirt/e15_4_inline_specialize_devirt_probe.ax.in` to `locks:` for `--opt-remarks`/`--emit=opt-stats` wiring and P15 probe import updates.

## Verification
- `python .claude/skills/axiom-tasks/scripts/taskctl.py lint _workspaces/tasks/todo/T798h-e18-8-small-float-structs-in-registers.md`: PASS (`OK`)
- `python .claude/skills/axiom-tasks/scripts/taskctl.py unblock T798h --note "..."`: PASS (`unblocked T798h`)
- `python .claude/skills/axiom-tasks/scripts/taskctl.py validate`: PASS (`OK (1108 tasks)`)
- `python tools/harness_check.py`: 0 new problems (only 2 pre-existing unrelated problems in `T559y`, `T559z`)

## Files changed
- _workspaces/tasks/todo/T798h-e18-8-small-float-structs-in-registers.md
