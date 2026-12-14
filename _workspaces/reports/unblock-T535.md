# Unblock T535

## Tóm tắt
Task `T535` (E13.4 — khiên chống khai thác nhị phân `--hardened` cho x86-64: Intel CET, KCFI, stack canary, stack-clash guard và zero-padding) bị chặn ở bước kiểm tra quyền sở hữu tệp trước khi sửa mã vì thiếu khai báo `locks:` cho các tệp dùng chung trong driver CLI, backend session, PE linker và bảng kiểm định mã hóa GNU `as`. Kiến trúc sư đã rà soát toàn bộ chuỗi truyền cờ và re-export mô-đun (`compiler/driver/{opts,pipeline,mod}.ax`, `compiler/backend/{session,mod}.ax`, `compiler/link/{pe,linker,mod}.ax` và `tests/encode/axiom/gnu_as_vectors.ax`), xác nhận không có xung đột khóa với `T479` đang chạy (`tests/conformance/p12/e12_5_multiversioning`), bổ sung đầy đủ `locks:` cùng hướng dẫn phạm vi vào `T535` và mở khóa (`unblock`). Toàn bộ kiểm định bảng việc (`lint`, `validate`, `harness_check.py`) đều đạt (`0` lỗi).

## Decision
**Option selected:** Extend `T535` front-matter `locks:` (and clarify `Scope`) with the shared files required to parse/thread `--hardened`, `--cfi=type-hash`, and `--stack-protector=strong`, emit PE GuardCF / Load Config metadata, and regenerate the verbatim `encode.ax` embed in `tests/encode/axiom/gnu_as_vectors.ax`, then `unblock T535`.

### Options considered
1. **Extend `T535` `locks:` and unblock (chosen):** All required edits are direct vertical plumbing for `T535`'s existing acceptance criteria and have zero overlap with active task `T479` (`tests/conformance/p12/e12_5_multiversioning`). Also includes the facade re-export modules (`compiler/driver/mod.ax`, `compiler/backend/mod.ax`, `compiler/link/mod.ax`) so adding constants/overloads does not trigger a second lock blocker.
2. **Split CLI/linker plumbing into a prerequisite task:** Unnecessary overhead; the plumbing is small, cohesive with `T535`, and cannot be meaningfully tested end-to-end without the x64 codegen pass.

### Audit notes
- `compiler/driver/cli.ax` does not exist; CLI option parsing and usage text live in `compiler/driver/opts.ax` and are re-exported via `compiler/driver/mod.ax`.
- `compiler/obj/` does not need edits because the PE linker (`compiler/link/pe.ax`, `compiler/link/linker.ax`) constructs the PE Optional Header (`DllCharacteristics`, `PE_DIR_LOAD_CONFIG`) and Load Config Directory directly from the linked COFF buffers.
- `tools/gen_encode_tests.py` and `tests/encode/encode_tests.inc` are intentionally excluded from `locks:`: `bootstrap/axiom0` is frozen at `axiom0-frozen`, so new x64 instruction encodings added to `compiler/target/x64/encode.ax` only require running `python tools/gen_encode_tests.py` to refresh the verbatim embed in `tests/encode/axiom/gnu_as_vectors.ax` (keeping `gen_encode_tests.py check` green).
- `tools/axtest.py` already passes `// flags:` through `common_flags()` for both `build` and `run`.

## Verification
- `python .claude/skills/axiom-tasks/scripts/taskctl.py unblock T535 --reason "added locks for driver, backend session, PE linker, and gnu_as_vectors.ax"` -> `unblocked T535`
- `python .claude/skills/axiom-tasks/scripts/taskctl.py lint _workspaces/tasks/todo/T535-e13-4-hardened-binary-exploit-mitigation-shield-x64.md` -> `OK`
- `python .claude/skills/axiom-tasks/scripts/taskctl.py validate` -> `OK (872 tasks)`
- `python .claude/skills/axiom-tasks/scripts/harness_check.py` -> `HARNESS OK`

## Files changed
- _workspaces/tasks/todo/T535-e13-4-hardened-binary-exploit-mitigation-shield-x64.md
- _workspaces/reports/unblock-T535.md
