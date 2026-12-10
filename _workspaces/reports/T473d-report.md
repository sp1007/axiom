# T473d report — E12.4: over-aligned x86-64 frames (RSP realignment, 32-byte V256 slots, aligned slot forms)

## Summary
Round 0. SPEC-43 AXS-SBE-021 rule 1 / ADR-0060 D2 is implemented for every stack object with alignment > 16:
V256 value and spill slots, 32-byte mask slots, locals of `@align(32)` / `@align(64)` types, and LIR slots
(ABI indirect copies included) whose type alignment is > 16. Such a function realigns RSP in its prologue and
addresses the over-aligned objects from the realigned RSP. Its 32-byte slot loads/stores use VMOVDQA. Every other
function keeps its exact bytes. Non-SIMD objects (e.g. `tests/run/numeric/boundary.ax`,
`tests/run/volatile/volatile_and_unaligned_run.ax`, std included, at -O0 and -O1) are byte-identical to those of
the seed compiler `axiomc2_O1_9e3f972b4d731de4` (HEAD sources before this task).

## Design: base register = realigned RSP
Choice: the aligned base is **RSP itself**, with no dedicated callee-saved base register. Reasons:
- RSP never moves between MIs in a body. Calls store outgoing arguments with `mov [rsp+k]`, and there is no
  alloca. The only intra-MI `sub rsp`/`add rsp` scratch sequences (SSE2 fallbacks, gather, VPERMD selector,
  panic call) work on registers and on fresh scratch space below RSP. None of them reads a frame operand
  while RSP is displaced.
- A dedicated base (RBX) would have to be removed from the -O1 allocator. It is also clobbered explicitly by
  several MI expansions (`uoverflow`, i128, XCHG; see `extra_callee_mask` in `x64_frame_lower_opt_in_arena`).

### Frame shape (for T068, Win64 unwind)
```
            incoming stack args          [rbp + 16 + 8*i]   (unchanged; home area at [rbp+16..rbp+48))
            return address               [rbp + 8]
rbp ->      saved RBP                    [rbp]
            pushed callee-saved GPRs     [rbp - 8 .. rbp - C]  (C = 8 * #pushed; -O0: all 7, C = 56)
            RBP area                     [rbp - C - R1 .. rbp - C)
              XMM6..15 save area (16-aligned, RBP-relative, -O1 only)
              every slot / spill slot with alignment <= 16 (negative RBP offsets, as before)
            (gap: 0 .. A-16 bytes dropped by `and rsp, -A`, plus slack up to the next multiple of A)
            RSP area                     [rsp + shadow .. rsp + S2)
              every object with alignment > 16, at aligned non-negative RSP offsets
rsp ->      outgoing-argument area       [rsp .. rsp + shadow)   (shadow >= 32)
```
- Prologue:
  - `push rbp; mov rbp, rsp`
  - the callee-saved pushes (masked as before)
  - `and rsp, -A` (`48 83 E4 E0` for A = 32, `48 83 E4 C0` for A = 64; imm32 form for A > 128)
  - `test [rsp], eax` (`85 04 24`): touches the new top, which is less than A - 16 bytes below the last push,
    so the following `sub` / page probe still lands within one page of a touched address
  - `sub rsp, frame_size`, with the same inline page probe as before when frame_size > 4096
  - the RBP-relative XMM6..15 saves.

  `frame_size` = `align_up(align_up(R1, 16) + align_up(S2, 16), A)`. It is a multiple of A, so RSP is
  A-aligned in the body, and large enough that the RSP area never overlaps the RBP area, whatever amount
  `and` dropped.
- Epilogue: RBP-relative XMM restores, then `lea rsp, [rbp - C]` (`mov rsp, rbp` when C = 0), then the pops,
  `pop rbp`, `ret`.
- Unwind notes for T068:
  - The frame needs a frame register (RBP, `UWOP_SET_FPREG` with offset 0 after `mov rbp, rsp`). The pushes
    are ordinary `UWOP_PUSH_NONVOL`.
  - The `and` / `test` / `sub` do not need to be described because the frame pointer is established
    (the usual MSVC dynamic-realignment model).
  - The XMM saves are RBP-relative (`[rbp - C - 16k]`). An unwinder needs them as `UWOP_SAVE_XMM128`
    relative to the frame register, or T068 must lay them out relative to the established frame pointer.
- Encoding of the layout: the trailer of `X64FrameLayout.slot_offsets` gained a 7th word (`X64_FRAME_META_WORDS`
  6 → 7) holding A (0 = not realigned).
  - A realigned -O0 frame now writes the trailer too: default 7-register mask, 56 bytes, no XMM saves.
  - An RSP-area slot is stored as `X64_FRAME_RSP_SLOT_BIAS (0x40000000) + rsp_offset`, and
    `x64_frame_rewrite_ops` turns it into `[rsp + rsp_offset]`.
  - Accessor: `x64_frame_realign(layout)`.

### Aligned slot forms
- `X64_MI_MOV` with size 32 encodes VMOVDQA (load/store) when the address is provably 32-byte aligned: base
  RSP, no index, not RIP-relative, `x64_frame_realign(layout) >= 32` and `disp % 32 == 0`. A misplaced slot
  therefore faults instead of passing silently.
- Any other 32-byte access keeps VMOVDQU. This covers pointer-based `X64_MI_VEC_LOAD/STORE` (the pointee's
  alignment is not known) and RBP-based addresses.
- V256 vreg slots (-O0) and V256 spill slots (-O1, `x64_stack_slot_alloc_for_interval` callers) now carry
  alignment 32 instead of 16.

### MI verifier
For a realigned frame, `x64_verify_checked` replaces the `(frame_size + callee_bytes) % 16` rule with: A is a
power of two > 16 and `frame_size % A == 0`. Otherwise it returns `X64_VERIFY_ERR_ALIGNMENT`. Unrealigned frames
are checked as before.

## Tests
- **`tests/run/simd/overaligned_frame/`** — 4 run tests. Each runs in `--interp`, native and native -O1, and
  checks the exact stdout and exit code. The expected values were computed independently in Python and by
  hand, not taken from the oracle.
  - `oa_v256_spills.ax`:
    - an `avx2` function with 18 live `i32x8` and 2 `f64x4` values across calls;
    - prints three vectors lane by lane, the f64 lanes, a mixed accumulation and a float sum.
  - `oa_align_locals.ax`:
    - `@align(32)` and `@align(64)` locals, a function holding both, and three `@align(32)` locals;
    - prints `(address % align) == 0` (expected `true`) and the data;
    - entered through wrappers with differently sized frames.
  - `oa_recursion.ax`:
    - `rec` recurses 6 and 10 levels through an `@align(64)` frame and counts the aligned activations;
    - it is called directly from `main` and through `shift`, whose frame is 16 bytes larger, so the entry
      RSP is at the other residue modulo 32;
    - `vrec` recurses 5 levels through an avx2 frame with an address-taken `i32x8`.
  - `oa_stack_args.ax`: 7-parameter `@align(64)` and 6-parameter avx2 functions. Parameters 5.. are read
    through RBP after the realignment.
- **`tests/lir/overaligned_frame/`** — `oa_frames.ax` (helper), `check_oa_frames.py`, `check_oa_frames.test`.
  The object is built at -O0 and -O1, and the check prints `OA-FRAMES PASS`. It checks:
  - `v256_fn`: the pushes are followed by `48 83 E4 E0`, `test [rsp]` and `sub rsp`. Every `ret` is preceded by
    pops, and those by `lea rsp, [rbp - k]` / `mov rsp, rbp`. Every YMM slot access is RSP-relative,
    `disp % 32 == 0`, and VMOVDQA (at least 2, no VMOVDQU on RSP, none on RBP).
  - `a64_fn`: `48 83 E4 C0` and the RSP restore.
  - `scalar_fn` and `a16_fn` (`@align(16)` only): the classic frame — `sub rsp`, no `and rsp`, `add rsp` +
    pops before `ret`, no RSP restore.
  - Every `and` / `lea rsp` / `test` / `vmovdqa` / `vmovdqu` found is re-assembled with GNU as, and the bytes
    must match.

## Deviations / notes
- **Emitters live in `frame.ax`.** The realigned prologue/epilogue emitters (`x64_emit_prologue_realigned`,
  `x64_emit_epilogue_realigned`) are in `compiler/target/x64/frame.ax`, not `encode.ax`.
  - `tests/encode/axiom/gnu_as_vectors.ax` is a committed, generated verbatim copy of `encode.ax`, checked by
    `encode/encode_tables_current.test`.
  - Changing `encode.ax` would require regenerating that file, which is outside this task's paths.
  - The emitters only call existing `encode.ax` primitives (`x64_and_ri`, `x64_test_rm`, `x64_lea`, …), all of
    which are already validated against GNU as. `encode.ax` is unchanged.
- **No isel change was needed.** Slot accesses are size-32 `X64_MI_MOV`s whose form is chosen in the encoder
  from the rewritten address and the layout.
- **32-byte mask slots** (`Mask` with more than 16 lanes) are also 32-aligned, so a function holding one is
  realigned. This is harmless and keeps every size-32 slot MOV eligible for VMOVDQA.
- **Very large alignments.** For `@align(N)` with N ≥ 4096, the `and` can drop almost a page. The `test [rsp]`
  touch right after it keeps the probe distance within one page.

## Test results
All runs used `build-T473d`, built from HEAD 4d18c851 plus this task's changes.

**Build:** `python tools/build_axiomc.py --out build-T473d` passed:
- STAGE1 OK;
- SEED-A OK (seed `axiomc2_O1_9e3f972b4d731de4`), STAGE2 OK, STAGE3 OK;
- FIXED-POINT (O1) OK, sha256 9dbb7caf…;
- STAGE0-GUARD OK (6 smoke programs, including "Xin chào thế giới").

**Tests under `axiomc2.exe`, `-j 2`, `--exclude-requires axiom0-internal`:**

| Run | Total | Pass | Fail | Skip | WEAK-NATIVE |
|-----|-------|------|------|------|-------------|
| Own (`overaligned_frame`, `--no-cache`) | 13 | 13 | 0 | 0 | 0 |
| Groups `run/simd lir/simd lir/overaligned_frame conformance/p12 abi/ encode/ mir/simd stack_probe stack-probe frame` | 858 | 850 | 0 | 8 | 0 |
| `--affected compiler/target/x64/frame.ax` | 147 | 135 | 0 | 12 | 0 |
| `bundles_current` (every `tests/selfhost/*/bundles_current.test`) | 34 | 34 | 0 | 0 | 0 |
| `--smoke` | 59 | 59 | 0 | 0 | 3 |

- The 13 own tests are the 4 run tests in 3 modes each (interp, native, native-O1) plus the frame check. The
  frame check prints OA-FRAMES PASS.
- The groups run includes:
  - all of `tests/run/simd/**`, among them `avx2_native` and `sse2_native`;
  - `tests/abi/**`, among them `win64_simd`;
  - the stack-probe and frame tests.
- The `--affected` run includes the selfhost isel/encode/backend/driver ids.
- The 3 WEAK-NATIVE entries in the smoke run are the pre-existing ones that T473b also reported:
  `fuzz/qa_seed_test.ax` (native and native-O1) and `opt/qa_dce_run.ax`.
- Skips come from the runner (`skip-unless`/requires directives). None are in this task's directories.
- An intermediate build that edited `encode.ax` failed `encode/encode_tables_current.test`. This is why the
  emitters moved to `frame.ax` (see Deviations). The final tree leaves `encode.ax` untouched, and that test
  passes.

**Byte identity of non-realigned code:** the following objects are byte-identical between the seed compiler
(HEAD sources before this task) and `build-T473d/axiomc2.exe`, at the default level and at -O1:
- `tests/run/numeric/boundary.ax`;
- `tests/run/volatile/volatile_and_unaligned_run.ax`.

Both include std, and neither contains an over-aligned object.

**Archcheck:** `tools/archcheck.py` scanned 270 files with 0 violations.

## Files changed
- compiler/target/x64/frame.ax
- tests/run/simd/overaligned_frame/oa_v256_spills.ax
- tests/run/simd/overaligned_frame/oa_align_locals.ax
- tests/run/simd/overaligned_frame/oa_recursion.ax
- tests/run/simd/overaligned_frame/oa_stack_args.ax
- tests/lir/overaligned_frame/oa_frames.ax
- tests/lir/overaligned_frame/check_oa_frames.py
- tests/lir/overaligned_frame/check_oa_frames.test
- _workspaces/reports/T473d-report.md

STATUS: COMPLETE round=0
