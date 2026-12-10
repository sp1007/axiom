---
id: T473d
title: E12.4 — x86-64 over-aligned frames — RSP realignment in prologue/epilogue, 32-byte aligned V256 slots and aligned 256-bit slot forms
phase: P12-numeric-floating-point-simd
owner: axiom-backend
reviewer: axiom-qa
model: opus
gate_model: sonnet
depends: [T473b]
priority: 162
status: done
attempts: 1
paths: [tests/run/simd/overaligned_frame, tests/lir/overaligned_frame, compiler/target/x64/encode.ax, compiler/target/x64/frame.ax, compiler/target/x64/isel.ax]
locks: []
spec: [spec/SPEC-43-simd-backend.md, spec/decisions/ADR-0060-simd-fma-software-fallback-and-overaligned-frames.md, spec/decisions/ADR-0056-simd-x64-feature-gated-backend-split.md, tasks/0344, tasks/0403]
covers: [REQ-SIMD-040, REQ-SIMD-191]
started: 2026-12-10 01:48:51
finished: 2026-12-10 10:28:21
---
# T473d — Over-aligned x86-64 frames (AXS-SBE-021 rule 1)

## Goal
A function whose frame holds any stack object with alignment greater than 16 (V256 value and spill slots,
`@align(32)`/`@align(64)` locals, ABI indirect copies) gets an RSP realigned to that alignment. Such objects
are addressed from an aligned base, so their runtime addresses really satisfy the declared alignment. V256
slot accesses then use the aligned forms. This is the follow-up from T473b (QA judgement 1, ADR-0060 D2) and
must land before T473c selects aligned or non-temporal 256-bit stores.

## Scope
- `compiler/target/x64/frame.ax`:
  - Compute the frame's maximum object alignment `A`.
  - When `A > 16`, lay out the over-aligned area relative to an aligned base: RSP after `and rsp, -A`, or a
    dedicated callee-saved base register that is saved and restored. The engineer chooses and documents the
    choice. Incoming stack arguments and the RBP-based callee-saved save area stay RBP-relative.
  - Keep the outgoing argument area and the 16-byte call-site alignment correct.
- `compiler/target/x64/encode.ax`:
  - Prologue/epilogue variants that emit `and rsp, -A` after the frame pointer is set up and restore RSP from
    RBP in the epilogue (AXS-SBE-021 rule 1).
  - Functions with `A <= 16` keep exactly their current bytes.
- `compiler/target/x64/isel.ax` / `frame.ax`: V256 slot loads/stores switch from VMOVDQU/VMOVUPS/VMOVUPD to
  VMOVDQA/VMOVAPS/VMOVAPD once slots are 32-byte aligned, so a misaligned slot faults instead of passing
  silently.
- MI verifier (if it checks frame invariants): accept the realigned frame shape.

## Acceptance
- [ ] `tests/run/simd/overaligned_frame/*.ax` pass under `--interp`, native and native `-O1`, with checked
  observable results (`WEAK-NATIVE 0`). Required cases:
  - an `avx2` function with many live `i32x8`/`f64x4` values across calls (forces V256 spills) that prints its
    results;
  - a function with an `@align(32)` local and one with an `@align(64)` local that print
    `(address % align) == 0` (expected `true`) plus the data;
  - recursion of depth >= 3 through an over-aligned frame, called from a 16-byte-aligned frame and from an
    8-mod-16 call site (odd number of pushes);
  - an over-aligned function that takes more than four arguments, so stack-passed arguments are read through
    RBP after realignment.
- [ ] An MI/objdump-level test (`tests/lir/overaligned_frame`) shows `and rsp, -32` (`48 83 E4 E0`) in the
  prologue of a V256 function, the RSP restore in its epilogue, and `VMOVDQA`/`VMOVAPS` for its slots; a non-SIMD
  function's encoding is unchanged.
- [ ] The existing `tests/run/simd/avx2_native`, `tests/run/simd/sse2_native` and `tests/abi/win64_simd` groups
  still pass.
- [ ] The per-task gate suite passes in `build-snap-T473d` under `axiomc2.exe`, including the selfhost
  `isel`/`encode`/`backend` groups (frame and encode changed); `archcheck.py` is clean.
- [ ] The report `_workspaces/reports/T473d-report.md` describes the frame shape (base register, offsets, save
  area) for the later Win64 unwind task T068 and lists the exact `## Files changed`.

## Out of scope
- YMM register allocation (`REG_CLASS_VEC256`); the slot model of T472/T473b stays.
- Win64 unwind info (T068) and non-temporal stores (T473c).
- AVX-512 / 64-byte vector types.

## Notes
- `encode.ax` and `frame.ax` are shared by several todo tasks (T699c/d/h, T514c, T477), hence `locks:`. Keep
  the diff focused.
- `bootstrap/axiom0` is frozen (ROADMAP R3); compiler code stays within the `SPEC-00 §9` self-host subset.
- Canonical syntax (`axiom-syntax`): `=` only, `.` paths.

## Log
- 2026-12-09 created by architect (T473b QA follow-up 1, ADR-0060 D2)
- 2026-12-10 01:48:51 started (attempt 1) 
- 2026-12-10 10:28:21 accepted by QA -> done
