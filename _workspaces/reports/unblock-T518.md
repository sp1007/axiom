# Unblock report — T518

## Tóm tắt
Task `T518` bị chặn do thiếu quyền khóa (`locks:`) đối với các tệp compiler chia sẻ cần thiết để đăng ký mã lỗi hằng thời gian (`AX_SEC_TIMING_LEAK` v.v.), gắn bộ kiểm chứng hằng thời gian MIR vào `verify_mir`, thực thi các sub-opcode rào chắn/chọn không rẽ nhánh mới trong interpreter oracle, và bảo toàn liveness toán hạng dưới `-O1` DCE. Sau khi kiểm tra kiến trúc phân tầng (`tools/archcheck_rules.txt`), kiểm thử mã lỗi (`tests/run/diag_code_names`), encoder x86-64 (`CMOVcc`/`LFENCE` đã có sẵn), và xác nhận không chồng chéo với task đang chạy `T499i`, tôi đã bổ sung `locks: [compiler/diag/code.ax, compiler/verify/verifier.ax, compiler/interp/interp.ax, compiler/opt/dce.ax]` vào `T518` và mở khóa (`unblock`) task.

## Decision
- **Classification:** TYPE A / board lock-scope update (no spec or ADR change required; `tools/archcheck_rules.txt` line 28 already places `verify` directly above `mir` under `INV-LAYER-001`).
- **Locks added to `T518`:**
  1. `compiler/diag/code.ax` — register SPEC-53 T518 diagnostic codes (`AX_SEC_TIMING_LEAK = 215u32` matching `compiler/diag/ux2/mod.ax:91`, plus related secret/constant-time codes) in both `diag_code_name` and `diag_code_default_message`. Verified `tests/run/diag_code_names/diag_code_names_probe.ax.in` sweeps `0..=255` without a hardcoded count pin, only requiring both tables to agree.
  2. `compiler/verify/verifier.ax` — wire MIR constant-time verification (`compiler/mir/ct_verify.ax`) into `verify_mir` and recognize new `MIR_STMT_ATOMIC` barrier/select sub-opcodes.
  3. `compiler/interp/interp.ax` — dispatch new `MIR_STMT_ATOMIC` barrier/select sub-opcodes for differential `interp`/`native`/`native-O1` parity.
  4. `compiler/opt/dce.ax` — added proactively after auditing `compiler/opt/`: `dce.ax:310-324` filters `MIR_STMT_ATOMIC` liveness accounting by explicit `aop` sub-opcode ranges, so any new sub-opcodes above `MIR_UNALIGNED_STORE` must be counted there to prevent `-O1` DCE from eliminating operands of `black_box`, `ct_select`, or `zeroize`. (`const_fold.ax:1654` already treats all `MIR_STMT_ATOMIC` as barriers, and `cfg_simp.ax` delegates to `mir_bb_has_sync_barrier` in `compiler/mir`.)
- **Checked & not needed:**
  - `tests/encode/axiom/gnu_as_vectors.ax`: `compiler/target/x64/encode.ax` already implements `X64_MI_CMOVCC` (`x64_cmovcc_rr`/`x64_cmovcc_rm`) and `X64_MI_LFENCE` (`x64_lfence`), so no new encoder instructions are required.
  - `tests/run/diag_code_names/`: no exact count pin; passes automatically as long as `diag_code_name` and `diag_code_default_message` stay in sync.
- **Overlap check with active `T499i`:** Zero overlap (`T499i` owns `compiler/types/typeck.ax`, `compiler/types/check` and locks `compiler/README.md`, `tools/archcheck_rules.txt`, `tools/affected_map.txt`).

## Verification
- `python .claude/skills/axiom-tasks/scripts/taskctl.py unblock T518` — PASS (`unblocked T518`)
- `python .claude/skills/axiom-tasks/scripts/taskctl.py lint _workspaces/tasks/todo/T518-e13-4-constant-time-secret-verifier-barrier-codegen.md` — PASS
- `python .claude/skills/axiom-tasks/scripts/taskctl.py validate` — PASS (`OK (872 tasks)`)
- `python .claude/skills/axiom-tasks/scripts/harness_check.py` — PASS

## Files changed
- _workspaces/tasks/todo/T518-e13-4-constant-time-secret-verifier-barrier-codegen.md
- _workspaces/reports/unblock-T518.md
