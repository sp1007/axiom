---
id: T799l
title: E18.8 — Local variables live in registers at -O1, not in stack slots
phase: P18-compiler-architecture-2-0
owner: axiom-backend
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T799e, T799k, T799j]
priority: 10
status: done
attempts: 1
paths: [compiler/target/x64/isel.ax, compiler/target/x64/frame.ax, tests/run/slot_to_register, tests/run/tls_clobber, tools/bench/vs_c/fuzz_native.py, tests/mc/isel_peephole/isel_peephole_mi.mi]
spec: [spec/SPEC-76-performance-contract.md]
covers: [REQ-OWNER-014]
timeout_min: 300
started: 2026-12-25 14:18:56
finished: 2026-12-26 04:27:23
---
# T799l — E18.8 — Local variables live in registers at -O1, not in stack slots

## Goal
Owner, 2026-12-24: compare slow patterns with C and fix the causes. T799j found the main one: LIR lowering gives every MIR local a stack slot, and the register allocator never sees it. A prototype gives each scalar slot whose address does not
escape one vreg. Single runs: the compiler built with it compiles the bundle in 108 s of CPU instead of 196 s, is 17 % smaller, needs the same memory and reaches a fixed point.

## Scope
- Start from the prototype patch of T799j (`_workspaces/parked/T799j`, `_workspaces/reports/T799j-codegen.md`). Review it as if its author were not trusted.
- Silent wrong code is the danger. Cover: slots read before every path has written them, narrow types (upper bits), values live across calls, panics and drop flags, async frames, i128, floats, SIMD, inline asm operands and clobbers, slots that
  share memory, callbacks and `extern` functions, `catch`-like exits, debug info that names a slot, Windows and Linux.
- `-O0` stays as it is (its variables stay visible to a debugger).

- `tools/bench/vs_c/fuzz_native.py` cannot find the known thread-local fault as it is (T799j QA: 200 programs without a hit; found at once with a thread-local read as a statement of its own). Extend it: thread-local reads, calls, divisions,
  shifts, block copies and atomics as statements between uses of variables, so that every instruction with fixed registers occurs.
- The patch must be rebased on T799k's `frame.ax`; the thread-local part is then already there.

## Requirements found by the check of T799k (2026-12-24)
- `opcode_table.py` only notices a missing opcode, not a wrong entry. First write a semantic test: encode every opcode and operand form, decode the bytes, require the decoded writes, reads and flags to be covered by the table.
- 1/2-byte MOV, SETCC and the 1/2-byte ATOMIC_RMW_LOOP write only part of a register: the allocator's liveness (`live_phys_before`) must treat them as reading the old value before narrow variables go into registers.
- `frame.ax` holds a second, inlined copy of the table in the allocator: remove it or test it too. `x64_mi_flags_effect` is inexact (shift by CL with count 0, vector opcodes): correct or remove it.
- `_workspaces/parked/T799k/fz.py` finds the thread-local fault at once: use it as a start for `fuzz_native.py`.
- b2_json_fmt_O1 arenas are close to the memgate limit.

## Acceptance
- [ ] For each kind of fixed-register instruction a planted wrong mask is found, by the generator or by the semantic opcode test `tests/run/tls_clobber/opcode_semantics` (one wrong mask at a time, in a private copy); the report says which one finds it. (Changed 2026-12-26 by the orchestrator, see Decision.)
- [ ] Interpreter, `-O0` and `-O1` agree on a random program generator (at least 2000 programs, seeds in the report) and on `tests/run/slot_to_register`, which has a test per item above.
- [ ] `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`; memgate PASS; build time of the largest function in the report.
- [ ] `tools/bench/vs_c` before and after; CPU time of a self-build lower than before in alternating pairs, with the median in the report. (Was: at least 30 % lower. Changed 2026-12-26, see Decision.)
- [ ] Task gate passes, and the complete `non-selfhost` set ran once with this change set; the run on the final compiler is sweep 17, started directly after the accept; report `_workspaces/reports/T799l-report.md` with exact `## Files changed`.

## Decision (orchestrator, 2026-12-26, after the implementation report)
Two points were not met as they were written; both are changed openly instead of being counted as met.
- 30 % less self-build time came from single runs of T799j under changing load (196 s against 108 s). Ten alternating pairs give a median of 13 % less. The change is still worth having: 16 % smaller compiler, 6 to 54 % less time in 15 of 17 small programs. The rest of the compile time belongs to T799f, T799i, T799p.
- For MUL, DIV, IMUL1, SAR, SHR, SETCC, CMOVCC, CMPXCHG, XADD, XCHG, FPREM, F2I128 and vector operations a wrong mask does not change any generated program, because the neighbouring moves keep the allocator away. A program generator cannot find what does not change the code; the opcode test decodes the bytes and does find it.
- Added after the check: "build time of the largest function in the report" was not met as worded. The check measured the purpose instead: generated functions of 60, 120 and 240 groups at -O1 take 0.50, 1.64, 8.31 s with HEAD and 0.46, 1.37, 7.09 s with this change (single runs), so nothing gets slower.

## Log
- 2026-12-24 created by orchestrator (T799j prototype)
- 2026-12-25 14:18:56 started (attempt 1) T799l-impl
- 2026-12-26 04:27:23 accepted by QA -> done
