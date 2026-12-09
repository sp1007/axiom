# ADR-0060 — Exact software fallback for vector `fma`; over-aligned x64 frames before aligned/non-temporal 256-bit forms

Status: accepted (2026-12-09, architect, triage of the T473b / T514a / T514b follow-ups). Class: TYPE B (D1 picks
the mechanism for an existing SPEC-41 obligation; D2 states AXS-SBE-021 rule 1 precisely and orders T473c after
it). Revisit: no.

## Tóm tắt

QA của T473b phát hiện hai việc còn thiếu ở backend SIMD x64.
(1) Nhánh dự phòng của `simd_fma` cho f64 khi hàm không bật `fma` (từ T472) sinh MULPD + ADDPD, tức là làm tròn
hai lần: bản native in "unfused" trong khi `--interp` in "fused". Điều này vi phạm SPEC-41 AXS-FLT-014 mục 3.
Quyết định (D1): thuật toán fma chính xác chỉ có **một** bản, viết bằng Axiom trong `std.core.float`
(`fma_f64`/`fma_f32`, đã có và đã đúng). Native khi thiếu `fma` phải cho kết quả trùng từng bit với bản đó, và cách
ưu tiên là hạ `simd_fma` thành lời gọi theo từng lane tới bản đó ngay ở MIR, để bộ đánh dấu emission thấy hàm được
gọi. Không được chèn lời gọi ở LIR (bài học T514a). Nhánh f32 cũng đi đường này để tránh lỗi làm tròn hai lần.
(2) Khung stack x64 chưa căn 32 byte. Quyết định (D2): áp dụng đúng AXS-SBE-021 mục 1 cho **mọi** đối tượng stack có
align > 16 (không chỉ slot V256). Hàm nào có đối tượng như vậy thì căn lại RSP trong prologue và khôi phục trong
epilogue; hàm khác giữ nguyên từng byte. T473c (non-temporal 256 bit) phụ thuộc task này (T473d).
Task: T472a (D1), T473d (D2).

## Context

- `_workspaces/reports/T473b-qa.md` judgement 2: `simd_fma(f64x2)` with a = 1+2^-30, b = 1-2^-30, c = -1 prints
  "unfused" natively (baseline body) and "fused" under `--interp`. The non-FMA3 branch of `X64_MI_VEC_FMA` in
  `compiler/target/x64/frame.ax` is MULPD + ADDPD although its comment claims "Dekker exact product + TwoSum".
  The f32 branch forms the product exactly in f64, adds `f64(c)` and rounds to f32. That is a double rounding
  (f64 then f32), which is not guaranteed to equal a single rounding of the exact `a*b + c`.
- `std/core/float.ax` already has exact scalar `fma_f64` / `fma_f32`, written in Axiom (ROADMAP R8). `f64.fma`
  uses them.
- `_workspaces/reports/T473b-report.md` "Deviations": V256 slots are RBP-relative and only 16-byte aligned. Every
  256-bit memory access therefore uses VMOVDQU/VMOVUPS/VMOVUPD, and non-temporal 256-bit stores are not selected.
  SPEC-43 AXS-SBE-021 rule 1 already requires a dynamic `AND rsp, -32` when a function has a 32-byte-aligned slot.
  The prologue/epilogue code (`x64_emit_prologue_*`, `x64_emit_epilogue_*`) lives in
  `compiler/target/x64/encode.ax`, which was outside T473b's paths.
- T473c (todo) adds `store_nontemporal256_*` and a streaming-copy test. `VMOVNTDQ`/`VMOVNTPS ymm` fault on a
  misaligned address, and a stack buffer declared with 32-byte alignment is not actually 32-byte aligned today.

## Options

D1 (where the exact fallback lives):
- (a) Hand-written machine code in `frame.ax`: Veltkamp split / Dekker two-product plus a correctly rounded
  three-term sum, with overflow, subnormal and special-value handling. This is a second implementation of the
  same algorithm in a form that cannot be tested in isolation, and it is long and error-prone.
- (b) A call inserted at LIR level to the std routine. The MIR-level emission marker (`compiler/driver/pipeline.ax`,
  T514a) would not see the callee, which can give undefined-symbol links, especially in freestanding builds.
- (c) **Chosen:** when the function's effective features lack `fma`, lower the float `simd_fma` at MIR level to
  per-lane calls of `std.core.float` `fma_f64` / `fma_f32`. Native and the oracle then run the same algorithm, the
  callee is a normal MIR function constant (so it is emitted, also freestanding, since `std.core` is available
  there), and there is one implementation.

D2 (scope of realignment):
- (a) Only V256 slots. This leaves `@align(32/64)` locals broken in the same way.
- (b) **Chosen:** any stack object whose alignment is greater than 16, rounded up to the largest such alignment.

## Decision

- **D1.** The native result of `simd_fma` / `fma` on float vectors without the `fma` feature MUST be bit-identical
  to lane-wise `std.core.float` `fma_f64` / `fma_f32` (SPEC-41 AXS-FLT-014 rule 3). The mechanism is a MIR-level
  per-lane lowering to those routines, chosen from the function's effective feature set (`@target_feature` plus
  `--target-feature`, as computed for T476). The non-FMA3 `X64_MI_VEC_FMA` path in `frame.ax` is then unreachable.
  It becomes an internal error, so a fallback that silently skips fusion cannot come back. With `fma` the
  VFMADD213 path (T473b) is unchanged.
  - Fallback mechanism: if the MIR builder cannot see the effective feature set and threading it through would
    exceed the task, option (a) is acceptable **only** if it reproduces the std routine bit-for-bit on the whole
    acceptance corpus. The implementer records the choice in the report.
- **D2.** Implement AXS-SBE-021 rule 1 exactly. A function whose frame holds any object with alignment `A > 16`
  (V256 spill/value slots, `@align(N)` locals, ABI indirect copies) realigns:
  1. After `push rbp; mov rbp, rsp`, and after saving the callee-saved registers whose offsets are RBP-based,
     the prologue emits `and rsp, -A`, then `sub rsp, size`.
  2. Over-aligned objects are addressed from an aligned base, not from RBP. The base is RSP or a dedicated
     callee-saved register; the engineer chooses. Incoming stack arguments stay RBP-relative.
  3. The epilogue restores RSP from RBP.
  Every other function keeps its exact current bytes. Once alignment holds, V256 slot loads/stores switch to the
  aligned forms (VMOVDQA/VMOVAPS/VMOVAPD), so any misalignment bug faults loudly instead of silently costing
  speed.
  - Win64 unwind (T068, todo) must describe such frames with a frame register; T473d records the frame shape in
    its report for T068.
- **Ordering.** T473c depends on T473d. T473c may select `VMOVNTDQ`/`VMOVNTPS ymm` only for pointers whose
  alignment the program states (the `unsafe` contract of `store_nontemporal256_*`). Its tests may place 32-byte
  aligned destination buffers on the stack only because T473d guarantees that alignment.

## Consequences

- New tasks: T472a (D1), T473d (D2). T473c gains `depends: T473d`.
- Baseline (`fma`-less) vector fma becomes a per-lane call. It is slower but correct. Performance work stays after
  the core tasks (owner decision, memory "cross-language perf later").
- No spec text changes: SPEC-41 AXS-FLT-014 and SPEC-43 AXS-SBE-021 already state the obligations. This ADR fixes
  how they are met.

## Sources

`spec/SPEC-41-floating-point.md` AXS-FLT-014; `spec/SPEC-43-simd-backend.md` AXS-SBE-021, AXS-SBE-022;
`spec/decisions/ADR-0056-simd-x64-feature-gated-backend-split.md`; `_workspaces/reports/T473b-qa.md`,
`_workspaces/reports/T473b-report.md`; tasks/0341, tasks/0344, tasks/0403.
