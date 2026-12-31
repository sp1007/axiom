---
id: T799b
title: E18.8 — Small programs do not pay memory for std code that they never call (memory ratchet of `b2_json_fmt`)
phase: P18-compiler-architecture-2-0
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: sonnet
depends: [T558a]
priority: 10
status: done
attempts: 1
paths: [compiler/driver/pipeline.ax, compiler/resolve, compiler/types/check, compiler/mir/builder.ax, tests/perf/memory, tests/run/mem_report, spec/decisions/ADR-0064-compiler-memory-budget-streaming-pipeline.md]
spec: [spec/SPEC-76-performance-contract.md, spec/decisions/ADR-0064-compiler-memory-budget-streaming-pipeline.md]
covers: [REQ-OWNER-012]
timeout_min: 300
started: 2026-12-28 21:42:10
finished: 2026-12-28 22:26:29
---
# T799b — E18.8 — Small programs do not pay memory for std code that they never call (memory ratchet of `b2_json_fmt`)

## Goal
Correct additions to std stop failing the memory gate of unrelated tasks, because functions that a program does not reach cost (almost) nothing after parsing.

Facts (T651l-qa round 1, 2026-12-24): `b2_json_fmt_O1` has 13644037 arena bytes in `tests/perf/memory/baseline.json`; the limit is +2 % = 13916917. T651l alone (about 100 lines of `std.fs`) reaches +1.9 %;
T651l's std with the compiler of T558a takes 13925288 (+2.06 %) and fails. Each was within the limit alone. T651e, T651m and T559a add more std code.

## Scope
- Measure first: which phase (tokens, AST, resolve, types, THIR, MIR, ownership check) spends the arena bytes of `b2` at HEAD, and which share belongs to functions of std that the program never reaches.
- Reduce it with the smallest safe change: for example no THIR/MIR/ownership work for unreachable non-generic std functions, or releasing their data early. Errors in the user's own unreachable functions are still
  reported, and `check` of std itself checks everything.
- Then lower the baseline with `--update-baseline`. Raising a number is the last resort: only with the measurement, a reasoned amendment of ADR-0064 and `--allow-raise`.
- Say in the report what compile time does (`wc`, `json_fmt`, self-build CPU seconds); this belongs to the owner's wish for faster compiles (T799).

- T651e (2026-12-24) raises the arena baseline of `b2_json_fmt_O1` to its measured number, because HEAD was already at the limit. This task must bring it back to 13644037 or lower.
- The std index keeps the text of every std file, also of the other system (Linux files cost b2 +9500 bytes); five declarations in `host.ax` cost +20000. File paths are stored in arenas, so the number depends on the length of the root path: make the measurement independent of it.

## Acceptance
- [ ] `b2_json_fmt_O1` arenas are at most 13644037 bytes and the baseline is lowered to the measured number; two root paths of different length give the same number.
- [ ] memgate passes at HEAD with at least 3 % headroom on `b2_json_fmt_O1` against the present baseline number, or the ADR amendment says why not.
- [ ] A test shows that the cost of unreachable std functions stays small: the same program with a much larger unused module stays within a fixed bound.
- [ ] Diagnostics are unchanged (ui tests); output files of unchanged programs are byte-identical.
- [ ] `FIXED-POINT (O1) OK`; the task gate passes; report `_workspaces/reports/T799b-report.md` with exact `## Files changed`.

## Until this task is done
- A gate whose only failure is `b2_json_fmt_O1` and whose number equals HEAD's (within 0.1 %) is not a failure of that task. QA measures HEAD to prove it.

## Out of scope
- Precompiled std modules (T799 plans them), `docs/`, `bootstrap/axiom0/`.

## Log
- 2026-12-24 created by orchestrator (T651l-qa round 1)
- 2026-12-24 architect (unblock-T558a cycle 2): priority 13: Linux (T651b, T651f) uses `pipeline.ax` first; the exception below keeps other gates free until then
- 2026-12-28 21:42:10 started (attempt 1) T799b-impl
- 2026-12-29 architect unblock after QA FAIL round 0: the only finding is run/mem_report check_monotone asserting arenas never shrink between stages, which the proj-arena release legitimately breaks (lex 7858 < source 13029). paths extended with tests/run/mem_report; fix round updates the invariant (monotone except the proj release step, proj == 0 afterwards), everything else already QA-verified.
- 2026-12-28 22:26:29 accepted by QA -> done
- 2026-12-30 10:14:06 reconciled: nothing to commit (already in history under another subject)
