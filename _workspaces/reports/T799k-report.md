# T799k report — thread-local access clobbers registers at -O1

## Summary

Fixed in `compiler/target/x64/frame.ax`: TLS_ADDR now records RAX, RCX and its destination; an opcode unknown to any of
the register, flag or forwarding functions now counts as writing and reading everything and ends the scans; and a second
reachable fault of the same class is fixed (a function with inline asm did not preserve its caller's callee-saved
registers). Fixed point, stage-0 guard, task gate and full-corpus memgate pass.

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

The peephole def mask is now the allocator's mask (at HEAD the two differed only by the missing KCFI_CHECK and
ENDBR64 entries).

`tests/run/tls_clobber/opcode_table.test` reads the `X64_MI_*` constants of encode.ax and isel.ax (88) and fails when
one is not named in `mi_inst_phys_def_mask`, the two use-mask functions or `x64_mi_flags_effect`, or when the default is
no longer "everything". Checked: it fails on HEAD's frame.ax and with an invented opcode 74 added.

## The other wrong entries: reachable today or not

| entry | today | evidence / reason |
|---|---|---|
| INLINE_ASM: callee-saved registers not saved | **reachable, wrong result** | `asm_callee_saved.ax`: HEAD's compiler exits 139 at -O0 (the caller keeps a destination address in RBX across the call); fixed: 56750 at -O0 and -O1. An earlier probe printed 420505 instead of 420542 at -O1 |
| `mi_rax_dead_after` ignored block live-out | no | LIR virtual registers are block-local; the objects of examples/json_fmt and tests/run/numeric/intrinsic_ops.ax are byte-identical before and after. T799l makes it reachable |
| 1/2-byte MOV counted as a kill | no | isel clears the register (`mov $0, rcx; mov cl`) before a partial load |
| KCFI_CHECK: peephole missed R11/R10, flags "preserve" | no | always followed by the indirect CALL, which reads the operand register, clobbers R11 and the flags |
| VEC_STORE / VEC_MEM_MASKED passed by the forwarding scan | no program written | needs a store through a vector pointer into a slot that is also read directly as `[rbp-x]`; address-taken storage is read through a register pointer in the code seen. The scan stops there now |
| FPREM scratch at [RSP] passed by the scan | no | writes below the outgoing-argument area, never an `[rbp-x]` slot |
| vector opcodes taken as "overwrites EFLAGS" | no | isel keeps no flags across a vector operation |

Not fixed, noted: inline asm does not preserve any register between two `asm` blocks of one function (the compiler may
use it in between). That is the existing semantics, not a save-set fault.

## Is `@thread_local` in std affected today?

No miscompiled function found. Method: seven std/run programs (fiber_nested, qa_fiber_many, panic_containment,
spawn_join_basic, local_executor_rc, two_threads_one_panics, block_on_basic) built to objects at -O0 and -O1 with
HEAD's compiler and the fixed one; every function containing `mov %gs:0x58,%rax` compared instruction by instruction
(16 functions per level: fiber create/resume/yield/slot lookup/id, spawn closure and trampoline, task poll functions,
`thread_local_cleanup`, fiber panic hook; all four std files that declare thread-locals).

4 functions differ at -O0 and 2 at -O1. All differences are the same kind, a move through RAX that is now folded
because TLS_ADDR is known to overwrite RAX:

```
HEAD:  mov -0x90(%rbp),%rax; sub $0x1,%rax; mov %rax,%r11; mov %gs:0x58,%rax; mov _tls_index,%ecx; ...
fixed: mov -0x90(%rbp),%r11; sub $0x1,%r11;                mov %gs:0x58,%rax; mov _tls_index,%ecx; ...
```

(`lookup_slot` -O1.) In every other instruction the two compilers agree, so HEAD's code kept no value in RAX or RCX
across a thread-local access in these functions. The limit of this answer: it covers the functions those seven programs
instantiate. User code is affected (the reproducer).

## Tests (fail before, pass after)

| test | HEAD -O0 | HEAD -O1 | fixed -O0/-O1 |
|---|---|---|---|
| tls_read.ax (1015 1017 2030 1015 43 1022 7) | ok | `7 1017 1022 1015 43 7 7` | ok |
| tls_narrow_write_loop.ax (... 1015 215 1000 1000 1275 1491) | ok | `... 7 7 1000 1000 1275 350` | ok |
| asm_callee_saved.ax (56750) | exit 139 | ok | ok |
| opcode_table.test | fails (functions absent) | | OK (88 opcodes) |

Narrow (i32/u8) thread-locals do not fail on HEAD: their load starts with `xor rcx,rcx`, which already stops forwarding,
and narrow stores are not forwarded.

## Commands and results

- `python .claude/skills/axiom-tasks/scripts/taskctl.py snapshot T799k` -> HEAD ca77c4d + 6 files.
- `python tools/build_axiomc.py` (in build-snap-T799k) -> FIXED-POINT (O1) OK, sha256(axiomc2)==sha256(axiomc3)
  a1f98089a3350a42, 12954112 bytes; STAGE0-GUARD OK.
- `python tools/taskgate.py --task T799k --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal
  -j 2 --json-out ../_workspaces/artifacts/taskgate-T799k.json` -> exit 0: 182 ids, 220 results, 208 PASS, 0 FAIL,
  12 SKIP (axiom0-internal C drivers), WEAK-NATIVE 0, BASELINE OK, archcheck clean, memgate (small) PASS
  (b2_json_fmt_O1 arenas +1.9 %, under the 2 % limit). 6 full-bundle selfhost ids are deferred to the full run.
- Objects of examples/json_fmt and tests/run/numeric/intrinsic_ops.ax at -O1: byte-identical between HEAD's compiler and
  the fixed one.
- `python tools/memgate.py --corpus full --build-log <build_axiomc log>` -> MEMGATE PASS, 8 workloads
  (b2_json_fmt_O1 arenas +1.9 %; b5_selfbuild_O1 929.9 MB, +2.2 %, cap 1024; b6 low-memory 326.4 MB, cap 512).

## Files changed

- compiler/target/x64/frame.ax
- tests/run/tls_clobber/asm_callee_saved.ax
- tests/run/tls_clobber/opcode_table.py
- tests/run/tls_clobber/opcode_table.test
- tests/run/tls_clobber/tls_narrow_write_loop.ax
- tests/run/tls_clobber/tls_read.ax
- _workspaces/reports/T799k-report.md

STATUS: COMPLETE round=0
