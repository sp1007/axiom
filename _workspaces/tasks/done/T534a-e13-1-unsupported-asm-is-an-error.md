---
id: T534a
title: E13.1 — An assembler line the compiler does not know is an error; `@naked` functions contain only the author's code
phase: P13-low-level-systems-unsafe-frees
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T534, T651f, T799l]
priority: 10
status: done
attempts: 1
paths: [compiler/target/x64, compiler/driver/pipeline.ax, tests/ui/inline_asm, tests/run/inline_asm, tests/encode/axiom/gnu_as_vectors.ax]
spec: [spec/SPEC-50-unsafe-ub-ffi.md, spec/decisions/ADR-0057-boot-kernel-capability-primitives.md]
covers: [REQ-OWNER-008, REQ-OWNER-011]
started: 2026-12-26 11:23:25
finished: 2026-12-26 13:43:18
---
# T534a — E13.1 — An assembler line the compiler does not know is an error; `@naked` functions contain only the author's code

## Goal
`unsafe asm(..)` produces the written instructions or an error. Reproduced 2026-12-25:

| Program | Result today |
|---|---|
| `unsafe asm("cli; hlt")` | `check` and `build` exit 0, no byte is emitted |
| `unsafe asm("bswap rax; frobnicate rax, 7; out 32, al; mov rax, 5x", ..)` | only `bswap` is emitted, the other three lines vanish |
| `@naked unsafe fn f(p: *mut u64, b: u64) { unsafe asm("ret"); }`, called with the address of a variable that holds 77 (`-O0`) | the variable holds 1441488: code before the author's `ret` stores a register through the first argument |

## Scope
- `x64_encode_inline_asm_line` (`compiler/target/x64/encode.ax`) falls through without a result for an unknown mnemonic, a wrong operand, a wrong operand count, a bad number and a `.byte` value out of range. Make it return whether it encoded the line.
- One function answers for the check and for the code generation (encode into a scratch section), so that no second list of mnemonics exists. The driver asks it for every asm template in `check` and in `build`, also for functions that are never called and for
  uninstantiated generic functions. `run` keeps `AX_VERIFY_INLINE_ASM_IN_ORACLE`.
- The error is `AX_TARGET_UNSUPPORTED_OP` at the asm statement. It quotes the line and says what to write: ``` `hlt` is not supported in `unsafe asm`; write its bytes, e.g. `.byte 0xF4` ```. For a bad operand it names the operand.
- Comments, blank lines and separators stay accepted. Every template in `std/`, `examples/` and `tests/` still assembles to the same bytes.
- `@naked`: no prologue, no parameter spill, no register saving, no epilogue, at `-O0`, `-O1` and `-O2`, for any number and kind of parameters.
- The registers that the compiler saves around an asm statement follow from its outputs and `clobbers(..)`; today every function with asm saves 17 registers. A wrong small set is silent wrong code: use `tests/run/tls_clobber/opcode_table.py` (T799l) or a
  generated test that destroys each declared register. If this grows, leave the saving as it is and report a follow-up.

## Acceptance
- [ ] `tests/ui/inline_asm`: unknown mnemonic without and with operands, wrong operand, `.byte 300`, `mov rax, 5x`, an error in the second of three lines, one in a function that is never called. All accepted today.
- [ ] `tests/run/inline_asm`: the `@naked` program above with 0 to 6 parameters, pointer, integer and float, at `-O0`, `-O1`, `-O2`: exact stdout; the bytes of the function are exactly the author's.
- [ ] `tests/encode` and the existing `tests/run/inline_asm` pass; `FIXED-POINT (O1) OK`; the task gate passes.
- [ ] Report `_workspaces/reports/T534a-report.md` with exact `## Files changed`.

## Out of scope
- New instructions, labels and memory operands (T699c). `docs/`, `bootstrap/axiom0/`.

## Notes
- Programs: `_workspaces/parked/arch-findings-1225/asm1.ax`, `naked_param.ax`. No new diagnostic code: T699c adds finer ones with spans into the template.

## Log
- 2026-12-25 created by architect (arch-findings-1225; found by the check of T799k; reproduced)
- 2026-12-26 11:23:25 started (attempt 1) T534a-impl
- 2026-12-26 13:43:18 accepted by QA -> done
