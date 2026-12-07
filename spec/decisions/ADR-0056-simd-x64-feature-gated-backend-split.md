# ADR-0056 — Split of T473 (feature-gated SSE4.1/AVX2/FMA backend and `std.arch.x86_64`)

Status: accepted (2026-12-08, architect, unblock-T473). Class: TYPE B (architecture clarification:
layer ownership and task sequencing). Revisit: no.

## Tóm tắt

T473 bị chặn vì `paths:` chỉ có `isel.ax` và `std/arch/x86_64.ax`, trong khi phần mã máy thực sự được
chọn trong `compiler/target/x64/frame.ax` (bộ mã hoá MI vector, slot 16 byte, regalloc `Vec128`), cờ
tính năng (`target_has_sse41/avx2/fma`, `uses_vec256`) nằm trong `compiler/lir/builder.ax` mà
isel/frame bỏ qua, và prefetch/non-temporal không có đường nào từ mã nguồn xuống LIR. Lưu ý thêm: hiện
nay hàm `@target_feature("avx2")` dùng vector 256-bit bị dịch sai (LIR là `V256`, backend coi là 128-bit).
Quyết định: tách T473 thành ba task nối tiếp — T473a (truyền mặt nạ tính năng LIR → MI, các lệnh SSE4.1,
và làm `V256` đúng bằng hai nửa 128-bit), T473b (đường YMM/VEX thật cho AVX2/FMA, slot 32 byte, căn
`RSP` 32 byte, `VZEROUPPER`), T473c (`std.arch.x86_64` + móc MIR/interp cho prefetch, store
non-temporal, fence). Không cho phép "lách" bằng `.byte` qua inline asm. T473a phụ thuộc T476 (bảng
suy diễn tính năng và `--target-feature`). T474, T477, T312 đổi phụ thuộc sang các task mới.

## Context

- T473 (`_workspaces/reports/T473-report.md`) blocked before writing code: `paths:` =
  `compiler/target/x64/isel.ax`, `std/arch/x86_64.ax`, two test dirs.
- Facts at HEAD a3258401 (verified from the report and the tree):
  - `isel.ax` emits MI records (`X64_MI_VEC_BINOP`, `..._SELECT`, `..._FMA`); the bytes are chosen in
    `frame.ax` (`x64_encode_mi_vec_inst`, 16-byte spill slots, `REG_CLASS_VEC128` liveness/regalloc),
    which has no `0F 38`/`0F 3A` forms, no VEX/YMM, no 32-byte slot, no `VZEROUPPER`.
    `encode.ax` (T471) already has the VEX / opcode-map emitters (`x64_emit_vex`, `x64_vex_emit_rr`).
  - `compiler/lir/builder.ax` (`lb_apply_feature_token`) already reads `@target_feature` and sets
    `target_has_sse41/avx2/fma` and `uses_vec256`, and with `avx2` lowers vectors to `LIR_TYPE_V256`.
    isel/frame ignore those flags and treat every vector as 128-bit: a latent miscompile.
  - `LIR_INST_PREFETCH` / `LIR_MEM_FLAG_NONTEMPORAL` exist in LIR, isel and frame, but nothing in
    `compiler/mir`, `types`, `hir` or `interp` produces them.
  - T476 (doing) builds the `TargetDesc` implication DAG and `--target-feature`, and owns the
    call-site legality check for `std.arch.x86_64` intrinsics (SPEC-44).
- SPEC-43 AXS-SBE-022/042/043 name `isel.ax` / `frame.ax` as the place for the gated forms and
  `VZEROUPPER`, and require oracle parity (`AX_UNSAFE_INTERP_UB`, exit 125) for non-temporal stores.

## Options

1. Widen T473 to all files (isel, frame, mod, lir, lir builder, mir builder, interp, std). One task
   of ~3–4k lines across three layers and two owners' domains; violates the one-sitting rule and holds
   the hot `compiler/lir/builder.ax` / `compiler/mir/builder.ax` locks for a long time.
2. Keep T473 in `isel.ax` and emit SSE4.1/VEX bytes through `X64_MI_INLINE_ASM` `.byte` lines.
   Rejected: bypasses the MI verifier and the GNU-`as`-checked encoder, forces all-register clobbers,
   hard-codes slot addressing (engineer's analysis, report §2).
3. Split along the layers into three sequential tasks (chosen).
4. Provide `std.arch.x86_64` as plain Axiom (no-op prefetch, ordinary store). Rejected: emits no
   `PREFETCH*`/`MOVNT*`, so REQ-SIMD-009/010/172/173/255/279 and AXS-SBE-043 stay unmet.

## Decision

D1. T473 is superseded by:
- **T473a** (axiom-backend, opus) — per-body target-feature mask carried from LIR (`LirBody`) into
  the MI; SSE4.1 single-instruction forms (AXS-SBE-042 item 1) selected only when `sse4.1` is in the
  closure; `LIR_TYPE_V256` made correct on every target by lowering each V256 op as two 128-bit halves
  in 32-byte slots (+0/+16) through the existing SSE2/SSE4.1 path, with explicit handling of the
  cross-half ops (reduce, bitmask, high-half extract/insert, shuffle). After T473a no feature
  combination miscompiles.
- **T473b** (axiom-backend, opus) — native 256-bit VEX/`YMM` selection for `avx2`, FMA3
  (`VFMADD213PS/PD`, 128 and 256), `VGATHERDPS/PD`, 32-byte `RSP` alignment for frames holding V256
  slots, YMM spill around calls, `VZEROUPPER` per AXS-SBE-022. Ops without a native YMM form keep the
  T473a two-halves fallback.
- **T473c** (axiom-semantics, opus) — `std/arch/x86_64.ax` (`module std.arch.x86_64`) with the
  AXS-SBE-043 intrinsics; name-based MIR lowering of prefetch / non-temporal load-store into the
  existing LIR forms (`compiler/mir/builder.ax`, `compiler/lir/builder.ax`); interpreter semantics
  (no-op prefetch; non-temporal store with alignment/bounds trap `AX_UNSAFE_INTERP_UB`, exit 125);
  fences/`pause` reuse the existing `std.mem.mmio` barrier and `spin_loop_hint` lowering.
D2. Ordering: T473a depends on T472 and T476 (feature names and implication closure; T476 also edits
  the shared driver/typeck area). T473b depends on T473a. T473c depends on T473b and T476.
  `compiler/lir/lir.ax`, `compiler/lir/builder.ax`, `compiler/target/x64/mod.ax`,
  `compiler/mir/builder.ax`, `compiler/interp/interp.ax` are `locks:` (shared hot files);
  `isel.ax`/`frame.ax` are `paths:` of T473a and T473b.
D3. Requirement mapping: REQ-SIMD-093 → T473a, T473b, T473c (target-specific SIMD is an explicit
  backend facility); REQ-SIMD-255 (same invariant ANUM-28) → T473b, T473c; REQ-SIMD-009, 010, 117,
  172, 173, 279 → T473c.
D4. Dependents: T474 depends `T473` → `T473a, T473b, T473c`; T477 depends `T473` → `T473c`
  (it edits `std/arch/x86_64.ax`); T312 depends `T473` → `T473a, T473b, T473c`.

## Consequences

- No spec text changes: SPEC-43 already assigns the rules to `isel.ax`/`frame.ax`; its `T473`
  attributions are read as "T473a–c" through this ADR.
- The `@target_feature("avx2")` V256 miscompile is closed by T473a, before the YMM work.
- The E12.4 critical path grows by two sequential tasks; T474/T477 start later.

## Sources

`_workspaces/reports/T473-report.md`; `spec/SPEC-43-simd-backend.md` AXS-SBE-022, 040–043, 050;
`spec/SPEC-44-cpu-features-multiversioning.md`; `_workspaces/tasks/doing/T476-*.md`; tasks/0403 §82,
tasks/0407 §35, tasks/0341 §100, tasks/0344 §100; ADR-0005 (locks, native-after).
