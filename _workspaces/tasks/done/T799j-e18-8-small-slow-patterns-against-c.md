---
id: T799j
title: E18.8 — Small programs against C: find why generated code is slow, and draft the fixes
phase: P18-compiler-architecture-2-0
owner: axiom-backend
reviewer: axiom-qa
model: opus
gate_model: sonnet
depends: [T799]
priority: 11
status: done
attempts: 1
paths: [tools/bench/vs_c]
spec: [spec/SPEC-76-performance-contract.md]
covers: [REQ-OWNER-014]
started: 2026-12-24 14:01:49
finished: 2026-12-24 16:50:32
---
# T799j — E18.8 — Small programs against C: find why generated code is slow, and draft the fixes

## Goal
Owner, 2026-12-24: improving speed does not have to wait for a big project; write a few kinds of code that run slowly, compare with C, and most of the gain becomes visible. First case, measured on a busy machine: a byte-clearing
loop takes 6.5 to 9 s with axiomc `-O1`, 7 to 8 s with `-O2`, 0.45 s with gcc `-O1` and 0.11 s with gcc `-O2`. Loop variables stay in stack slots, and T799's QA found that the compiler itself comes out byte-identical at `-O1` and `-O2`.

## Scope
- `tools/bench/vs_c`: 12 to 16 pairs of the same small program in Axiom and in C, each showing one thing: byte loop, sum over an array and over a slice, bounds checks, nested loops (matrix), calls and recursion, struct passing and return, `Vec` push and
  index, `HashMap`, string building, iterator chain, closure, generic function, `match` on an enum, integer division and shifts, float loop, sorting. The Axiom version is written the obvious way, not tuned. Both must print the same result.
- One command that builds both (axiomc `-O0`, `-O1`, `-O2`; gcc `-O1`, `-O2`), runs them alternately, and prints a table with the minimum, the spread and the ratio to gcc. Each program takes 0.2 to 2 s in C or is scaled down for Axiom.
- For each ratio above 3: read the machine code of the hot loop and name the cause (variables in stack slots, reload after store, repeated bounds check, missed inlining, needless copies or drops, zero- and sign-extension pairs, long encodings, ...).
- Read which passes `-O1` and `-O2` really run in `build` (compiler/opt, compiler/backend, compiler/driver) and which exist but are not used. Is there a register allocator, and what does it hold in registers?

## Acceptance
- [ ] `_workspaces/reports/T799j-codegen.md`: the table, the cause for each slow pair with a short excerpt of machine code, the list of used and unused passes, and a ranking of causes by how many programs they slow down.
- [ ] Draft tasks (goal, files, acceptance with a target ratio, risk, order) for the best three to six. The cheap ones that need no new design come first; same results in the interpreter and at every level is a condition of each.
- [ ] Results agree between C and Axiom for every pair; a wrong result fails the command. Any miscompile found is reported at once with a small example.
- [ ] Report `_workspaces/reports/T799j-report.md` with exact `## Files changed`; task gate passes.

## Out of scope
- Changes to `compiler/` and `std/` (they are the drafts); LLVM; tuning the benchmark programs until they look good.

## Log
- 2026-12-24 created by orchestrator (owner request; replaces "performance against C only after the core tasks" for this kind of work)
- 2026-12-24 orchestrator: a linear-scan register allocator exists (T063, T627-T629), yet the measured loop keeps its variables in stack slots at -O1 and -O2: start there (not used, not on for this path, or are variables not promoted?)
- 2026-12-24 14:01:49 started (attempt 1) T799j-impl
- 2026-12-24 16:50:32 accepted by QA -> done
