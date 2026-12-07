# Unblock T473 (architect)

## Tóm tắt

T473 bị chặn đúng lý do: phần mã máy vector được chọn trong `compiler/target/x64/frame.ax`, cờ tính
năng nằm ở `compiler/lir/builder.ax` nhưng backend bỏ qua (nên hàm `@target_feature("avx2")` dùng
vector 256-bit hiện bị dịch sai), còn prefetch/store non-temporal chưa có đường nào từ mã nguồn xuống
LIR. Quyết định (ADR-0056): thay T473 bằng ba task nối tiếp — T473a (mặt nạ tính năng LIR → MI, lệnh
SSE4.1, làm `V256` đúng bằng hai nửa 128-bit; chờ T476), T473b (YMM/VEX thật cho AVX2/FMA, khung 32
byte, `VZEROUPPER`), T473c (`std.arch.x86_64` + móc MIR/interp; giao axiom-semantics). Không dùng mẹo
`.byte` qua inline asm. Hai việc từ gate T472: T541a (ưu tiên 0) sửa lỗi T541 đổi tên mọi phương thức
impl khiến `Foo$drop` thành `Foo$drop_1879048193` — nguyên nhân ở `compiler/mir/builder.ax`, không phải
`items.ax`; hai test hỏng được ghi vào baseline gắn T541a để các gate khác không bị chặn oan. T468a gỡ
dấu `native-after: T472` cũ ở `tests/conformance/p12/e12_3_simd_vectors`. Không bỏ yêu cầu nào.

## Decision

Classification: TYPE B (layer ownership and sequencing), recorded in
`spec/decisions/ADR-0056-simd-x64-feature-gated-backend-split.md`.

Options considered (detail in the ADR):
1. Widen T473 to every file: about 3–4k lines across three layers and two owner domains, and it would
   hold the hot `compiler/lir/builder.ax` and `compiler/mir/builder.ax` locks for a long time. Rejected.
2. Stay in `isel.ax` and emit bytes through `X64_MI_INLINE_ASM` `.byte`. This bypasses the MI
   verifier and the GNU-`as`-checked encoder. Rejected.
3. Split along the layers (chosen):
   - **T473a** (axiom-backend, opus; depends T472, T476):
     - Carry the per-body feature mask from LIR into the MI.
     - Add the SSE4.1 forms.
     - Make `V256` correct as two 128-bit halves in 32-byte slots. This closes the latent avx2 V256
       miscompile.
   - **T473b** (axiom-backend, opus; depends T473a):
     - Native AVX2 YMM/VEX selection, FMA3 and gather.
     - 32-byte stack alignment and YMM spills across calls.
     - `VZEROUPPER` per AXS-SBE-022.
   - **T473c** (axiom-semantics, opus; depends T473b, T476):
     - `std/arch/x86_64.ax`.
     - Name-based MIR lowering of prefetch and non-temporal load/store into the existing LIR forms.
     - Interpreter semantics, with a misalignment/OOB trap (exit 125).
4. Plain-Axiom `std.arch` (no-op prefetch, ordinary store) emits no `PREFETCH*`/`MOVNT*`, so the
   requirements would stay unmet. Rejected.

Sequencing:
- T473a depends on T476 (currently running). T476 provides the feature implication closure and
  `--target-feature`, and edits the neighbouring driver/typeck area.
- Shared hot files (`compiler/lir/lir.ax`, `compiler/lir/builder.ax`, `compiler/target/x64/mod.ax`,
  `compiler/mir/builder.ax`, `compiler/interp/interp.ax`) are declared as `locks:`.

Board changes:
- `taskctl.py supersede T473 --by T473c`.
- T474 depends: `T473` replaced by `T473a, T473b, T473c`, plus `T468a`.
- T477 depends: `T473` replaced by `T473c`.
- T312 depends: `T473` replaced by `T473a, T473b, T473c`, plus `T468a`.
- T313 depends: plus `T541a`.
- CATALOG:
  - REQ-SIMD-093 maps to T473a/b/c.
  - REQ-SIMD-255 maps to T473b/c.
  - REQ-SIMD-009/010/117/172/173/279 map to T473c.
  - REQ-SIMD-044/045 gain T468a.
  - REQ-ABI-018 gains T541a.

### T472-gate follow-up 1: drop symbol suffix

- The suspicion pointed at `compiler/types/check/items.ax`, but the root cause is elsewhere:
  - `items.ax` (`tc_mangle_drop_impls`) only assigns the symbol ids `0x70000000 + n`. It has been
    unchanged in this respect since T141 and T499h.
  - The regression comes from T541 (7fbb1dc3). In `compiler/mir/builder.ax` (~line 17724) it added
    `is_impl_w` and `has_dup = has_ext || is_impl_w || ...`.
  - As a result, every impl member is renamed through `mangle_collision_name(name, symbol)`, which
    produces `Foo$drop_1879048193`.
  - a2efe254 and T551 touch only typeck comptime checks.
- Fix task **T541a**:
  - Owner axiom-semantics (owner of `compiler/mir`). P13, priority 0, so it runs alone.
  - `paths: [tests/run/mangle]`, `locks: [compiler/mir/builder.ax, _workspaces/baseline-failures.txt]`.
  - Told not to touch `compiler/types`, which is held by T476.
- `run/mangle/drop_symbols.test` and `selfhost/stage1/stage1_bootstrap.test` are admitted to
  `_workspaces/baseline-failures.txt` against T541a. Both fail at HEAD independently of any task
  (evidence: T472-qa §6), so gates such as T476 are not blocked by them. T541a removes the lines.

### T472-gate follow-up 2: stale markers

- **T468a** (axiom-qa, reviewer axiom-architect, P12, sonnet):
  - Removes `// native-after: T472` from the 9 files of `tests/conformance/p12/e12_3_simd_vectors`.
    These files pass natively 27/27 without the markers.
  - Kept separate from T474, which would only run after T473a–c and so would have kept 13 native
    legs skipped for a long time.

Checks:
- `taskctl.py lint` passed on the 5 new files.
- `taskctl.py validate`: OK (833 tasks).
- `harness_check.py`: HARNESS OK.
- `reqcov.py --strict`: COVERAGE OK, gaps 0.

## Files changed
- spec/decisions/ADR-0056-simd-x64-feature-gated-backend-split.md
- spec/ROADMAP.md
- spec/requirements/CATALOG.md
- _workspaces/baseline-failures.txt
- _workspaces/tasks/todo/T473-e12-4-x64-sse41-avx2-fma-isel-std-arch.md
- _workspaces/tasks/done/T473-e12-4-x64-sse41-avx2-fma-isel-std-arch.md
- _workspaces/tasks/todo/T473a-e12-4-x64-feature-mask-sse41-v256-halves.md
- _workspaces/tasks/todo/T473b-e12-4-x64-avx2-fma-ymm-vex-vzeroupper.md
- _workspaces/tasks/todo/T473c-e12-4-std-arch-x86-64-intrinsics-mir-interp.md
- _workspaces/tasks/todo/T541a-fix-drop-impl-symbol-collision-suffix-regression.md
- _workspaces/tasks/todo/T468a-e12-3-conformance-remove-native-after-t472-markers.md
- _workspaces/tasks/todo/T474-e12-4-simd-backend-differential-conformance-suite.md
- _workspaces/tasks/todo/T477-e12-5-std-arch-cpuid-xgetbv-runtime-detect.md
- _workspaces/tasks/todo/T312-phase-p12-gate-numeric-floating-point-simd.md
- _workspaces/tasks/todo/T313-phase-p13-gate-low-level-systems-unsafe-freestanding-securit.md
- _workspaces/reports/T473-report.md
- _workspaces/reports/unblock-T473.md
