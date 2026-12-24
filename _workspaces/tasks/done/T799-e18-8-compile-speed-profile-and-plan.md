---
id: T799
title: E18.8 — Where the compiler spends its time: profile of the self-build and a ranked list of speed-ups
phase: P18-compiler-architecture-2-0
owner: axiom-qa
reviewer: axiom-architect
model: opus
gate_model: sonnet
depends: [T558b, T528a]
priority: 10
status: done
attempts: 1
paths: [tools/bench/compile_speed, _workspaces/reports/T799-profile.md]
spec: [spec/SPEC-76-performance-contract.md]
covers: [REQ-OWNER-014]
started: 2026-12-24 11:59:54
finished: 2026-12-24 14:01:07
---
# T799 — E18.8 — Where the compiler spends its time: profile of the self-build and a ranked list of speed-ups

## Goal
The owner wants faster compilation (2026-12-23). This task measures and names the causes; it changes no compiler source. One self-compile at `-O1` took about 910 s of CPU and
920 MB peak (T558a-report, one run on a loaded machine). Every stage build and most gates pay this cost.

First numbers (2026-12-24, `--time-passes`, `-O1`, compiler of HEAD `7791b60e`, loaded machine, two runs): **`typeck` 602 and 607 s**, `build` 84 s, `own` 40 and 44 s, `source` 5.5 s, `parse` 4 s,
`lex` 3 s, `hir` 2 s, `resolve` 1 s. Four fifths of a self-build are type checking, which looks like work that grows faster than the input.

## Scope
- **First step:** find the cause inside `typeck` and report it at once (function, why it is slow, growth, a fix tried in a private copy with its time), before the rest of the profile.
- Compile the compiler bundle at `-O0` and `-O1`, and two ordinary programs (`examples/json_fmt`, a small one). Record CPU time, not only wall time, and the peak memory. Repeat until
  the spread is known, and state the load of the machine. Use what exists: `--time-passes`, `--mem-report`, `tools/perf.py`.
- Split the time by stage (parse, resolve, type check, ownership, MIR, optimiser passes, code generation, register allocation, object, link), then name the functions behind the largest
  stages (sampling profiler or counters in a private copy of the sources).
- Look for cost that grows faster than the input: compile inputs of 1x, 2x and 4x size per stage.
- Compare the compiler built at `-O1` with the same compiler built at `-O2` as the build tool: time to compile the bundle, output still byte-identical.
- For every cause, estimate the gain, the risk and the files. Try the cheap ones in a private copy to confirm the estimate.
- Owner question: the self-build compiles one whole bundle and reuses nothing. Measure what per-module reuse would save (rebuild after a change in one module; precompiled `std` for
  ordinary programs), and what keeps the self-build from using it. A fixed-point check must still compile everything.
- Say which parts of a normal gate repeat a full compile without need, and what a cache or parallel code generation of modules could save on this 16 GB machine.

## Acceptance
- [ ] `_workspaces/reports/T799-profile.md`: the numbers with their spread, the share per stage (sum at least 95 % of the total), and a ranked list of speed-ups with measured or estimated gain.
- [ ] Draft task texts (goal, files, acceptance with a number) for the best three to five, each with byte-identical output as a condition, ready for the architect to put on the board.
- [ ] `tools/bench/compile_speed`: one command that repeats the measurement and prints a table.
- [ ] Report `_workspaces/reports/T799-report.md` with exact `## Files changed`; task gate passes.

## Out of scope
- Changes to `compiler/`, `std/` or the harness; speed of the generated programs (measured against C and Rust later); an LLVM backend.

## Log
- 2026-12-23 created by orchestrator (owner: faster compilation is welcome; Linux and safety fixes come first)
- 2026-12-24 orchestrator: priority 13 -> 10, no longer waits for T558a (nothing here changes the compiler); first numbers added
- 2026-12-24 11:59:57 started (attempt 1) T799-impl
- 2026-12-24 13:40 orchestrator: impl COMPLETE. Runs on the big bundle were stopped by the orchestrator (memory for T799e). Moved: `-O0` byte identity to T799e, the fix2 crash and its timing spread to T799f. The bundle at `-O0` and the compiler built at `-O2` stay unmeasured and must be named as such in the profile
- 2026-12-24 14:01:07 accepted by QA -> done
