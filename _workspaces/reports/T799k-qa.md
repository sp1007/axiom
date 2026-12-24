# T799k QA — Round 0

Note: the QA agent (opus) did the checks and wrote this text. Its first draft was not saved because it claimed that every encoder expansion had been read in full; the text below is the
corrected one, which says what was only skimmed. The orchestrator filed it on 2026-12-24 with the owner's consent.

- **NEW:** snapshot compiler `axiomc2.exe`, sha a1f98089a3350a42. Its `frame.ax` is identical to the main tree. The snapshot was not refreshed; only the four `qa_` tests were copied into it.
- **HEAD:** `compiler-cache/axiomc2_O1_bb551c95b9157a06.exe`.

## 1. The table against the encoder

**How it was checked**
- Read line by line: the main, object, i128 and scalar-float encoders; u128-to-float, float-to-i128, UDIV128, FPREM, KCFI, TLS and masked load/store/gather; the AVX2 forms, the prologues
  and epilogues, and the driver's jump/assert emission up to the assert message.
- Only part read: f16-to-f32.
- Checked by listing the register names used, not line by line: the f32/f64-to-f16 conversions and most of the SSE2/SSE4.1 vector code.

**Result**
- No entry found that records too few written registers. Implicit reads, memory writes and the two EFLAGS scanners are right for the code the selector emits today.
- TLS_ADDR writes RAX, RCX and op0. The selector always uses RAX as op0.

**Inexact entries, harmless today**
- **Partial writes:** `mi_is_partial_reg_write` is used only in the two dead-after scanners. The allocator's backward liveness scan (`live_phys_before`, about `frame.ax` 3558) still treats a
  1/2-byte MOV and SETCC as a full write that reads nothing. The register therefore counts as free between `mov rcx,0` and `mov cl,[m]`. From the code read, the selector emits these next to
  each other, so there is no known way to reach it now.
- **1/2-byte ATOMIC_RMW_LOOP:** it also writes only part of RAX and R8. The selector truncates the result afterwards.
- **`x64_mi_flags_effect`:** it calls shifts by CL a definite flag write, although count 0 keeps the flags, and it calls all vector opcodes a flag kill. Only re-exports of it were found, no use
  in the compiler.

## 2. Inline asm save set
- RBX, RSI, RDI, R12-R15 and all 128 bits of XMM6-XMM15 are saved.
- `qa_asm_abi.ax` fills all of them with patterns, calls nine functions that contain asm, and compares them plus RSP and RBP. NEW is intact at -O0 and -O1. HEAD exits 139 at -O0, and at -O1
  loses every one of the 17 registers.
- Covered frame forms: a stack argument, a frame above 4096 bytes, several outputs in callee-saved registers, asm in a loop, early return, and floats live across asm.
- `qa_asm_unwind_realign.ax` covers a 64-byte aligned frame and panics that unwind through asm functions. The checked results are right.
- `@naked`: the emitted instructions are the same as HEAD's in the -O0 diff.
- `extern "interrupt"`: stack alignment is right by reading. Handlers and `@entry` functions with asm now run `movaps`, which needs SSE enabled (see follow-ups).

## 3. Programs and code comparison
- 60 generated programs (seeds 1-60, 40 functions each) with thread-local reads and writes: interpreter, -O0 and -O1 agree on all. HEAD's -O1 is wrong on all 60.
- `qa_tls_shapes.ax`: 1, 2, 4 and 8 bytes, float, struct, pointer, conditions, call arguments, closures. All three agree.
- 46 ordinary programs at -O0 and -O1: all 92 executables are byte-identical to HEAD's. Three more sampled programs are compile-error tests. So functions without asm or thread-locals did not
  change in this sample.

## 4. Linux
- No ELF program was run. `build-snap-T651b` had no finished `axiomc2.exe`, and its `frame.ax` is HEAD's.
- T651b rejects `@thread_local` on Linux with an error. The report's remark that the TLS bytes are the same for ELF therefore has no effect today; that sequence would not work on Linux.
- CALL uses the Windows caller-saved set. That is right for plain `fn` on every system (ADR-0068 D2). No SysV call generation was found.

## 5. The table test
- `opcode_table.py` catches only a missing opcode. With TLS_ADDR and ATOMIC_RMW_LOOP set to "writes nothing" in a scratch copy, it still printed OK.
- A semantic check is needed before T799l.

## 6. Evidence
- **Build log:** FIXED-POINT (O1) OK and STAGE0-GUARD OK, same sha.
- **Gate log:** 208 PASS, 0 FAIL, 12 SKIP. The skips seen are `requires axiom0-internal` C drivers, which is right for this compiler.
- **memgate:** full corpus PASS. `b2_json_fmt_O1` arenas are at +1.9 % of a 2 % limit, so T799l has almost no room.
- **Own runs:** `tls_clobber` + `inline_asm` 22/22 PASS. Smoke set 97/97 PASS; two ids picked were not tests. archcheck: 0 violations.
- **Mutation** (single-pass build under the lock): RCX removed from the TLS entry, R15 and XMM15 removed from the asm entry.
  - `tls_read`, `tls_narrow_write_loop` and `qa_tls_generated` fail at -O1.
  - `qa_asm_abi` reports exactly R15 and XMM15.
  - The engineer's `asm_callee_saved.ax` does **not** notice this mutant, so `qa_asm_abi.ax` is needed.
  - `qa_tls_shapes` does not detect the TLS fault either; it is coverage only.

## 7. Requirements for T799l
1. A semantic table test: encode every opcode and operand form, decode the bytes, and require decoded writes, reads and flags to be covered by the table. It must fail for a wrong entry.
2. Partial writes (1/2-byte MOV, SETCC, 1/2-byte RMW loop) must count as reading the old register in the allocator's liveness, before narrow variables go into registers.
3. Remove the second, inlined copy of the table in the allocator (`frame.ax` 3265-3342), or test it too.
4. Correct or remove `x64_mi_flags_effect`.
5. When SysV calls arrive, CALL needs a set per convention: also writes RDI, RSI, XMM6-15; also reads RDI, RSI, XMM4-7 and AL.
6. `fz.py` (now `_workspaces/parked/T799k/fz.py`) finds the TLS fault at once; use it as a start for `fuzz_native.py`.

## Follow-ups for the architect (not caused by T799k)
1. **Silent wrong code:** unsupported inline-asm mnemonics are dropped without a message. `cli; hlt; ret` assembles to only `ret`, with exit code 0. `out 32, al` disappears the same way.
2. `@naked` functions with parameters emit `mov rax,rcx; mov [rax],rcx` before the author's asm, which writes through an argument. HEAD does the same.
3. Every function with asm now saves 17 registers, including each Linux syscall wrapper and interrupt handlers. The declared outputs and `clobbers(...)` could narrow this. Kernel entry code that
   runs before SSE is enabled would fault on the `movaps`.

## Files changed
- tests/run/tls_clobber/qa_asm_abi.ax
- tests/run/tls_clobber/qa_asm_unwind_realign.ax
- tests/run/tls_clobber/qa_tls_generated.ax
- tests/run/tls_clobber/qa_tls_shapes.ax

VERDICT: PASS round=0
