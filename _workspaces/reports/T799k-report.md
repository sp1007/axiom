# T799k report — thread-local access clobbers registers at -O1

## Summary (in progress)

## Cause
`X64_MI_TLS_ADDR` expands to `mov rax, gs:[0x58]; mov ecx, [_tls_index]; mov rax, [rax+rcx*8]; lea dst, [rax+off]`, so it
writes RAX, RCX and `dst`. `mi_inst_phys_def_mask` and `peep_inst_phys_def_mask` returned 0 for it, and the stop list
of `peep_opt_bb_stack` ended at `X64_MI_ATOMIC_RMW_LOOP`, one opcode earlier. In the reproducer the reload of `y` was
replaced by `mov rax, rcx`, and RCX held `_tls_index`. One emitter serves PE and ELF, so the bytes and the registers are
the same on both targets.

## Table: every opcode, what the encoder writes, what frame.ax records

"GPR" below means an allocatable register (RSP and RBP are not tracked). "Before" is HEAD, "now" is after the change.
"dead-after" = the scanners that take a register write as the end of the old value; "stop" = the stack-slot forwarding
scan; "flags" = `x64_mi_flags_effect` and the two EFLAGS scanners.

| opcodes (numbers) | encoder writes | recorded before | now |
|---|---|---|---|
| MOV (0) | op0 register (1/2-byte forms only the low part), or memory at op0 | op0; partial write counted as a full one in both dead-after scanners | op0; 1/2-byte form is not a kill |
| ADD SUB IMUL AND OR XOR SHL SAR SHR (1-3, 6-11) | op0; EFLAGS (shifts by CL = 0 none) | op0 | unchanged |
| LEA (12) | op0 | op0 | unchanged |
| CMP TEST (13, 14) | EFLAGS | no register | unchanged, now named |
| JMP JCC ASSERT (15, 16, 18) | nothing (ASSERT panic path never returns) | no register | unchanged, now named |
| MUL IDIV (4, 5) | RAX, RDX, EFLAGS | RAX, RDX | unchanged |
| CALL (17) | caller-saved set, EFLAGS | caller-saved set | unchanged |
| PUSH (19), POP (20) | RSP, memory; POP: op0 | POP: op0 | unchanged, PUSH named |
| SETCC (21), CMOVCC (23) | op1 (SETCC: low byte; CMOVCC: conditionally) | op1, excluded from dead-after | unchanged |
| RET (22) | leaves the function | no register | unchanged, named |
| XCHG LOCK_XADD (24, 25) | op0 / op1 registers, memory | those | unchanged |
| LOCK_CMPXCHG (26) | RAX, memory, EFLAGS | RAX | unchanged |
| LOCK_ADD SUB AND OR XOR (27-31) | memory, EFLAGS | no register | unchanged, named |
| MFENCE PAUSE COMPILER_BARRIER (32-34), SFENCE LFENCE (70, 71) | nothing | no register; BARRIER had FLAGS_NONE | named; BARRIER = preserve |
| ATOMIC_RMW_LOOP (35) | RAX, R8, memory, EFLAGS | RAX, R8 | unchanged |
| **TLS_ADDR (36)** | **RAX, RCX, op0** | **nothing**, and not in the stop list | RAX, RCX, op0; forwarding stops if it needs one of them; its RCX is not taken for a call argument |
| ADC SBB SHLD SHRD NEG NOT BSWAP BSR BSF LZCNT TZCNT POPCNT (37-40, 43-50) | op0 (register or memory), EFLAGS except NOT/BSWAP | op0 | unchanged |
| DIV IMUL1 (41, 42) | RAX, RDX, EFLAGS | RAX, RDX | unchanged |
| UDIV128 (51) | RAX, RCX, RDX, R8, R9 (R10, R11 read only) | RAX, RCX, RDX, R8-R11 (superset) | unchanged |
| FADD FSUB FMUL FDIV FSQRT CVTSI2F CVTTF2SI CVTF2F FXOR FAND (52-56, 58-62) | op0; no EFLAGS | op0 | unchanged |
| UCOMIS (57) | EFLAGS | no register | unchanged |
| FPREM (63) | RAX, XMM0, memory at [RSP], EFLAGS | RAX, XMM0; memory write not recorded (forwarding passed it) | forwarding stops |
| U128TOF (64) | RCX, R8, R9, XMM0, XMM1, EFLAGS | RAX, RCX, R8, R9, XMM0, XMM1 (superset) | unchanged |
| F2I128 (65) | RAX, RCX, RDX, R8, XMM1, EFLAGS | the same | unchanged |
| CVTF16_TO_F32 (66) | RAX, RCX, RDX, R8, R9, XMM0, EFLAGS | the same | unchanged |
| CVTF32_TO_F16, CVTF64_TO_F16 (67, 68) | RAX, RCX, RDX, R8, R9, EFLAGS | the same | unchanged |
| INLINE_ASM (69) | anything | all registers for liveness, **but no callee-saved register was saved for it** | all; the frame saves RBX RSI RDI R12-R15 XMM6-XMM15 |
| ENDBR64 (72) | nothing | no register (peephole: not named) | named |
| KCFI_CHECK (73) | R11, EFLAGS; reads op0 (R10) | peephole: **R11 not written, R10 not read**; flags effect "preserve" | R11 written, op0 read; flags "kill" |
| VEC_LOAD SPLAT EXTRACT INSERT BINOP UNOP SELECT FMA SHUFFLE BITMASK REDUCE (100-101, 103-112) | XMM0-5, RAX RCX RDX R8-R11 (subset per form); LOAD none of EFLAGS, some forms use SUB RSP | the superset; EFLAGS scanners took "vector = overwrites flags" | registers unchanged; scanners no longer count on a flag write |
| VEC_STORE (101), VEC_MEM_MASKED (113) | **memory through a pointer operand** | forwarding passed them | forwarding stops |
| PREFETCH (102) | nothing | no register | unchanged |
| any other value | - | no register, no flags, scans passed it | all registers read and written, EFLAGS read and written, all scans stop |

`tests/run/tls_clobber/opcode_table.test` reads the `X64_MI_*` constants of encode.ax and isel.ax (88) and fails when
one is not named in `mi_inst_phys_def_mask`, the two use-mask functions or `x64_mi_flags_effect`, or when the default is
no longer "everything". Checked: it fails on HEAD's frame.ax and with an invented opcode 74 added.

## Files changed

- compiler/target/x64/frame.ax
- tests/run/tls_clobber/asm_callee_saved.ax
- tests/run/tls_clobber/opcode_table.py
- tests/run/tls_clobber/opcode_table.test
- tests/run/tls_clobber/tls_narrow_write_loop.ax
- tests/run/tls_clobber/tls_read.ax
- _workspaces/reports/T799k-report.md
