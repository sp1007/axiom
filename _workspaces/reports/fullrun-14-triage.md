# `fullrun-14` Triage Report (HEAD `24e8357f`)

## Tóm tắt
Đợt quét Tier-1 `fullrun-14` (`9,216` test, `9,170` PASS, `memgate` M1 PASS 7/7) ghi nhận 2 lỗi hồi quy thực ngoài `_workspaces/baseline-failures.txt` (lỗi thứ 3 `perf/build_scaling/build_scaling_o1.test` đã PASS sạch khi chạy đơn `-j 1 --no-cache`, không cần tạo task). Kiểm tra lịch sử commit `ff07b51d..24e8357f` và mã nguồn `compiler/` xác nhận **cả 2 lỗi đều bắt nguồn từ cùng một commit T783 (`6dc89229`, giải phóng arena theo pha `AXS-MEM-004`)**:
1. **`run/opt_alias/qa_t545_strict_interp.test` (`static_atomic`) & `selfhost/own_mir_verify/qa_own_mir_diff_interp.ax` (`[interp]`)**: `Token.str_ptr` được cấp phát trong `LexResult.arena` (`compiler/lex/scanner.ax:625`) nhưng `copy_token_into` (`compiler/syntax/parse.ax:723`) chỉ sao chép nông con trỏ. Khi T783 giải phóng `ctx.lex_res.arena` sau `STAGE_PARSE`, `hir_clone_token` ở `STAGE_HIR` đọc vùng nhớ đã giải phóng (UAF) và bị interpreter bắt `AX_UNSAFE_INTERP_UB`. Đã tạo task ưu tiên 0 **T791** (`axiom-frontend`, `sonnet`).
2. **`link/dll/qa_dll_boundary.test`**: `thir_set_orig_item_name` / `thir_get_orig_item_name` (`compiler/types/types.ax:2597-2607`) gửi ké dữ liệu vào `thir.expr_variants` với khóa `(item as usize) | 1usize`. Khi T783 gọi `thir_release_expr_tables` cuối `build.collect` và giải phóng `thir.expr_variants`, bước `build.lir_encode` và `pipe_emit_axmeta_section` tra `orig_item_name` nhận về null và rơi về tên đã mangle `bare_impl_fn_2147483648` (`fake_sym_counter = 0x8000_0000`). Đã tạo task ưu tiên 0 **T792** (`axiom-semantics`, `sonnet`).

Cả 2 task đã qua `taskctl.py lint`, `taskctl.py validate` (`OK (902 tasks)`), `harness_check.py` (`HARNESS OK`) và `reqcov.py --strict` (`COVERAGE OK`).

## Root Cause Analysis

### 1. `run/opt_alias/qa_t545_strict_interp.test` (`static_atomic`) — T791
- **Culprit commit**: `6dc89229` (**T783**, `E18.8 — Phase lifetimes: audit and release token/parse/resolve/THIR arenas after their last consumer`).
- **Mechanism**:
  - `compiler/lex/scanner.ax:625` allocates string/byte-string literal bytes for `Token.str_ptr` in `res.arena` (`LexResult.arena`), not `parse_arena`.
  - `compiler/syntax/parse.ax:723-737` (`copy_token_into`) shallow-copies `dst.str_ptr = (*src).str_ptr`, leaving AST literal tokens pointing into `lex_res.arena`.
  - T783 added `pipe_release_lex_result` at the end of `STAGE_PARSE` (`compiler/driver/pipeline.ax:4451`) and already frees non-main `f_lex` per file in `pipeline_stage_parse` — both before `STAGE_HIR` runs `hir_clone_token` (`compiler/hir/hir.ax:554`).
  - `hir_clone_token` executes `*(buf + i) = *(src.str_ptr + i)` on the freed `lex_res.arena` pointer, triggering `AX_UNSAFE_INTERP_UB: pointer arithmetic on pointer outside live allocation` in the MIR interpreter (also observed in `selfhost/own_mir_verify/qa_own_mir_diff_interp.ax` `[interp]` during T557 QA).
- **Task filed**: `T791` (`priority: 0`, `owner: axiom-frontend`, `model: sonnet`, `gate_model: sonnet`, `phase: P18-compiler-architecture-2-0`).

### 2. `link/dll/qa_dll_boundary.test` — T792
- **Culprit commit**: `6dc89229` (**T783**).
- **Mechanism**:
  - `compiler/types/types.ax:2597-2607` piggybacks `thir_set_orig_item_name` / `thir_get_orig_item_name` onto `thir.expr_variants` using tagged keys `(item as usize) | 1usize`. (Note: `thir_set_mono_prepared` / `thir_is_mono_prepared` / `thir_get_mono_engine` at lines 2609-2620 similarly piggyback on key `1usize` in `expr_variants` / `expr_methods`.)
  - T783 calls `thir_release_expr_tables(mut_view(ctx.thir))` at the end of `build.collect` in `driver_emit_objmodel_filtered_ex` (`compiler/driver/pipeline.ax`), which frees `thir.expr_variants`.
  - Subsequent stages `pipe_emit_axmeta_section` (`compiler/driver/pipeline.ax:8740`) and `build.lir_encode` (`compiler/driver/pipeline.ax:10455`) call `thir_get_orig_item_name(view(ctx.thir), fn_item as *const HirItem)`. Because `expr_variants` is already freed/empty, the lookup returns null and `orig_fname_sv` falls back to `fname_sv`.
  - For a bare `@export` inherent `impl` method whose name collides with another `impl`'s non-exported method, `fname_sv` carries the `fake_sym_counter` disambiguation suffix (`2147483648 == 0x8000_0000` from `compiler/hir/lower.ax:2135` / `mb_preserve_orig_item_name` in `compiler/mir/builder.ax:20375`), so the DLL exports `bare_impl_fn_2147483648` instead of `bare_impl_fn`.
- **Task filed**: `T792` (`priority: 0`, `owner: axiom-semantics`, `model: sonnet`, `gate_model: sonnet`, `phase: P18-compiler-architecture-2-0`).

### 3. `perf/build_scaling/build_scaling_o1.test` (No task needed)
- Failed only under `-j 2` sweep load (`ratio 5.34 > 5.00`); passed cleanly in isolation (`-j 1 --no-cache`).

## Validation
- `python .claude/skills/axiom-tasks/scripts/taskctl.py lint _workspaces/tasks/todo/T791-fix-t783-token-str-ptr-uaf-in-hir-clone-token.md` → `OK`
- `python .claude/skills/axiom-tasks/scripts/taskctl.py lint _workspaces/tasks/todo/T792-fix-t783-preserve-orig-item-name-across-thir-release.md` → `OK`
- `python .claude/skills/axiom-tasks/scripts/taskctl.py validate` → `OK (902 tasks)`
- `python .claude/skills/axiom-tasks/scripts/harness_check.py` → `HARNESS OK`
- `python .claude/skills/axiom-tasks/scripts/reqcov.py --strict` → `COVERAGE OK (gaps: 0)`

## Files changed
- _workspaces/tasks/todo/T791-fix-t783-token-str-ptr-uaf-in-hir-clone-token.md
- _workspaces/tasks/todo/T792-fix-t783-preserve-orig-item-name-across-thir-release.md
