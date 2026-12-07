# T473 Report

Task: E12.4 — x86-64 SSE4.1/AVX2/FMA 256-bit vector instruction selection & `std.arch.x86_64` intrinsics.

Result: BLOCKED before any code was written. The task's `paths:`/`locks:` do not cover the files that must change. No source file was modified, so nothing in the main tree or in `build-snap-T473` needs reverting.

## Findings (evidence from reading the tree at HEAD a3258401)

1. **Encoding and frame layout live in `compiler/target/x64/frame.ax`, which is not in T473's `paths:`.**
   - T472 put the whole vector MI encoder there (`x64_encode_mi_vec_inst`, `x64_encode_mi_vec_mem_masked`, the 16-byte spill slots and `REG_CLASS_VEC128` liveness/regalloc). Its `paths:` listed `frame.ax`; T473's lists only `isel.ax`.
   - `isel.ax` only produces machine-IR records (`X64_MI_VEC_BINOP`, `..._SELECT`, `..._FMA` and so on). Each record carries `(kind, elem, sub, lanes)` packed into an immediate. The bytes are chosen in `frame.ax`.
   - `frame.ax` has no SSE4.1 (`0F 38`/`0F 3A`) selection, no VEX/YMM encoding, no 32-byte vector slot or move, no `VZEROUPPER`. `grep -n "uses_vec256\|vzeroupper" compiler/target/x64/frame.ax` finds nothing. `encode.ax` (T471) has the VEX/0F38/0F3A emitters, but `frame.ax` never calls them.
   - The task needs, in `frame.ax`:
     - SSE4.1 forms (`PMULLD`, `PCMPEQQ`, `PBLENDVB`/`BLENDVPS`/`BLENDVPD`, `PINSR*`/`PEXTR*`, `PMIN*`/`PMAX*`, `ROUNDPS`/`ROUNDPD`) chosen when `sse4.1` is on.
     - A 256-bit YMM path: 32-byte slots, 32-byte `RSP` alignment, YMM spills across calls, and VEX-encoded ops, FMA3, gather.
     - `VZEROUPPER` before `RET` and before calls to non-AVX callees (SPEC-43 AXS-SBE-022 says "`isel.ax` / `frame.ax`").
   - `compiler/target/x64/mod.ax` (re-exports) also has to change. It is not in T473's `paths:` or `locks:`.

2. **The only way to stay inside `isel.ax` would bypass the encoder.** `X64_MI_INLINE_ASM` accepts a `.byte` directive (`encode.ax:x64_encode_inline_asm_line`). I rejected using it to smuggle hand-assembled SSE4.1/VEX bytes through isel for these reasons:
   - It breaks the layering rule (isel → MI → encoder; the machine-IR verifier cannot see inside the raw bytes).
   - It treats every such instruction as an all-register clobber.
   - It would hard-code frame-slot addressing, because the helper registers must carry slot addresses.
   - The result would not be validated by the existing GNU-`as` encode tests.

3. **Source-level reachability for `std.arch.x86_64` needs the MIR layer, which is also outside `paths:`.**
   - Fences: only `std.mem.mmio.{memory_barrier, read_barrier, write_barrier}` are recognised by name in `compiler/mir/builder.ax` (`mb_try_build_volatile_call`). `std/arch/x86_64.ax` could wrap those for `sfence`/`lfence`/`mfence`. `pause` can wrap `std.sync.atomic.spin_loop_hint`.
   - Prefetch and non-temporal stores: `LIR_INST_PREFETCH` and `LIR_MEM_FLAG_NONTEMPORAL` exist in `lir.ax`, `isel.ax` and `frame.ax`. `grep -i "prefetch\|nontemporal"` over `compiler/mir`, `compiler/types`, `compiler/hir` and `compiler/interp` finds nothing. No source construct can produce them today.
   - A plain-Axiom `prefetch_t0` / `store_nontemporal_*` (no-op hint / ordinary aligned store) would pass `--interp` and native tests, but it would emit no `PREFETCH*` or `MOVNT*` instruction. That would not satisfy REQ-SIMD-009/010/172/173/255/279 or SPEC-43 AXS-SBE-043.
   - Real support needs a MIR/interp hook (`compiler/mir/builder.ax`, `compiler/lir/builder.ax` and the interpreter for the alignment/bounds trap parity of AXS-SBE-043 item 2). All of these are outside `paths:`.

4. **There is no target-feature plumbing in isel/frame yet, and T476 is in flight.**
   - `compiler/lir/builder.ax` already scans `@target_feature("...")` and sets `target_has_sse41`, `target_has_avx2`, `target_has_fma` and `uses_vec256` (`lb_apply_feature_token`). With `avx2` it already lowers vectors to `LIR_TYPE_V256` with 32-byte chunks.
   - `isel.ax` / `frame.ax` ignore these and treat every vector as 128-bit. So `@target_feature("avx2")` code with 256-bit vectors is currently miscompiled.
   - The gating bit has to be carried from LIR (`LirBody.frame_req` or a new per-body feature mask) into the MI. Both `lir.ax` and `builder.ax` are outside `paths:`.
   - T476 (driver `--target-feature`, `compiler/types`, `hir`, `verify`) is modifying related files in the same tree.

## What the architect needs to change

Widen T473 (or split it) so one owner holds all of the following:

- **Backend:**
  - `compiler/target/x64/isel.ax` and `compiler/target/x64/frame.ax`.
  - `compiler/target/x64/mod.ax` (re-exports).
  - `compiler/lir/lir.ax` and `compiler/lir/builder.ax`, for the per-body feature mask on `LirBody`, `VZEROUPPER` hints and prefetch/non-temporal lowering.
- **MIR/oracle (small):**
  - `compiler/mir/builder.ax` for name-based lowering of the `std.arch.x86_64` prefetch/non-temporal functions.
  - The interpreter for their semantics (no-op prefetch; aligned/bounds-checked non-temporal store).
- **Library and tests:** `std/arch/x86_64.ax` (plus a new `std/arch` dir entry), `tests/lir/simd_avx2`, `tests/run/simd/avx2_native`.

Suggested split, since this is large:

1. T473a: SSE4.1 gating plus the feature-mask plumbing (LIR → MI), with an `sse4.1` LIR/encode test.
2. T473b: AVX2/FMA 256-bit YMM path, 32-byte slots/alignment/call spills and `VZEROUPPER`.
3. T473c: `std.arch.x86_64` intrinsics plus MIR/interp hooks (prefetch, non-temporal, fences, SSE2/AVX2/FMA value intrinsics).

A design note for the encoder step. With the naive slot model, a 256-bit value occupies a 32-byte slot. Any V256 op without a native YMM form can fall back to two 128-bit halves at slot offsets +0/+16 through the existing SSE2 path, so every op stays correct. Horizontal ops that cross halves (reduce, bitmask, extract/insert in the high half, shuffle) need explicit handling.

## Verification

None run. No code was written. The main tree was not built, and `build-snap-T473` was not created.

## Files changed
- _workspaces/reports/T473-report.md

STATUS: BLOCKED paths/locks exclude compiler/target/x64/frame.ax (vector encoder, YMM slots, VZEROUPPER), compiler/target/x64/mod.ax, compiler/lir/{lir,builder}.ax (feature mask) and compiler/mir/builder.ax (prefetch/non-temporal lowering); T473 cannot be implemented in isel.ax and std/arch alone
