---
id: T799k
title: E18.8 — Reading a `@thread_local` static at -O1 can destroy a neighbouring variable (silent wrong result)
phase: P18-compiler-architecture-2-0
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T799e]
priority: 10
status: done
attempts: 1
paths: [compiler/target/x64/frame.ax, tests/run/tls_clobber]
spec: [spec/SPEC-17-diff-equivalence.md]
covers: [REQ-OWNER-014]
started: 2026-12-24 16:23:48
finished: 2026-12-24 19:35:48
---
# T799k — E18.8 — Reading a `@thread_local` static at -O1 can destroy a neighbouring variable (silent wrong result)

## Goal
Found by T799j (2026-12-24). The interpreter and `-O0` print 1015, `-O1` prints 7 with exit code 0:
```
@thread_local
static mut T: i64 = 7
fn f(a: i64, b: i64) -> i64 {
    let mut y: i64 = a
    y = y ^ b
    let t = unsafe { T }
    y = y ^ t
    y
}
fn main() -> i32 { print_int(f(1000, 24)); 0 }
```
`X64_MI_TLS_ADDR` writes rax, rcx and its destination, but nothing in `compiler/target/x64/frame.ax` records it: the stop list of `peep_opt_bb_stack` ends one opcode earlier, and `mi_inst_phys_def_mask` returns 0 for it; `peep_inst_phys_def_mask` must be checked too.

## Scope
- Record the registers that the TLS sequence writes in all three places (Windows and ELF sequences may differ).
- The whole class: compare **every** machine-IR opcode's emitted code with what these functions say about it (defs, uses, flags, memory). An opcode that they do not know must be treated as writing everything, or stop the compiler, so that a new opcode cannot repeat this.

## Acceptance
- [ ] `tests/run/tls_clobber`: the program above and variants (value in rax, in rcx, across two TLS accesses, TLS write, inside a loop, i32/u8 variables) agree in the interpreter, at `-O0` and at `-O1`; they fail before the fix.
- [ ] A table in the report: each opcode, registers written by the encoder, registers recorded; a test that fails when an opcode is missing.
- [ ] Is any use of `@thread_local` in std (thread, fiber, async) affected today? Answer with the machine code.
- [ ] Fixed point and stage-0 guard; memgate PASS; task gate passes; report `_workspaces/reports/T799k-report.md` with exact `## Files changed`.

## Log
- 2026-12-24 created by orchestrator (T799j); goes before the slot-to-register change, which puts many more values into registers
- 2026-12-24 16:23:48 started (attempt 1) T799k-impl
- 2026-12-24 19:35:48 accepted by QA -> done
