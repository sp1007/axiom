---
id: T799w
title: E18.8 — Self-build at `-O1` needs at most 900 MB (1035 MB today, above the 1024 MB cap)
phase: P18-compiler-architecture-2-0
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T588, T790]
priority: 9
status: done
attempts: 1
paths: [compiler/driver, compiler/syntax, compiler/resolve, compiler/types, compiler/typeck_traits, compiler/mir, compiler/own, compiler/lir, compiler/backend, compiler/opt, compiler/interp, compiler/interp_opt, tests/perf/memory, tools/build_axiomc.py]
spec: [spec/SPEC-76-performance-contract.md, spec/decisions/ADR-0064-compiler-memory-budget-streaming-pipeline.md]
covers: [REQ-OWNER-012]
timeout_min: 300
started: 2026-12-28 19:59:59
finished: 2026-12-28 21:11:02
---
# T799w — E18.8 — Self-build at `-O1` needs at most 900 MB

## Goal
memgate `b5_selfbuild_O1` has a cap of 1024 MB (ADR-0064 D2, M2). **It is already exceeded**, measured on 2026-12-28 with `--mem-report`
(peak_rss, each compiler built from its own tree): df6737fc 1001.9 MB (sweep 18), main b8ba1d66 (with T559 and T066, without T588) 1030.1 MB,
the same with T588 1035.5 MB; baseline 910, early-warning level 970. `b5_axiom0_stage1` is at 3700.7 MB, above its baseline limit of 3634 MB
(always-cap 4608), also with a freshly recorded stub list. The per-task gate runs only the small corpus, so it does not show this; a full sweep
cannot finish clean before this task is done. Bring the peak back below the warning level with room for new features.
No other task does this: T799b is about small programs (`b2`), T799f and T799i about CPU time.

## Scope
- Measure first: `--mem-report` for the `-O1` self-build at HEAD: bytes per arena and phase at the peak, and what grew since the baseline of 910 MB
  (compiler source growth, or a change that keeps data alive; T588 adds hidden views and temporaries).
- Reduce the peak with the smallest safe change (release earlier, smaller records, no duplicate data). Data released early must not be referred to later
  (the use-after-free of T791).
- Also report the two related numbers: the build where `axiomc1` compiles stage 2 without a seed (1042.7 MB, above the cap) and `b5_axiom0_stage1`
  (3700.7 MB, limit 3634 MB).
- No cap and no baseline number is raised.

## Acceptance
- [ ] `b5_selfbuild_O1` at most 900 MB with `--force --seed <seed>` (measured by memgate `--corpus full`, table before and after in the report).
- [ ] The same self-build without a seed stays below 1024 MB.
- [ ] Compiler output is byte-identical before and after for the self-build bundle and `tests/smoke.list` (`-O0` and `-O1`); `FIXED-POINT (O1) OK`,
      `STAGE0-GUARD OK`; self-build CPU time at most 3 % higher.
- [ ] `b5_axiom0_stage1` is back within its baseline limit; the task gate passes; report `_workspaces/reports/T799w-report.md` with exact `## Files changed`.

## Out of scope
- The `--low-memory` path (T651q). `docs/`, `bootstrap/axiom0/`.

## Log
- 2026-12-28 created by axiom-architect (T588-report.md: B5 above the early-warning level)
- 2026-12-28 orchestrator: measured on the merged main; the cap is exceeded (numbers in Goal). Caps stay as they are.
- 2026-12-28 19:59:59 started (attempt 1) T799w-impl
- 2026-12-29 architect unblock: impl proved the leak is the InterpCtx arena in compiler/interp/value.ax (heap_peak 1068.8 -> 870.1 MB in snapshot, output byte-identical); paths extended with compiler/interp and compiler/interp_opt, re-run impl. QA must also cover const str computed by a comptime fn (str_bytes may point into the eval arena).
- 2026-12-28 21:11:02 accepted by QA -> done
- 2026-12-30 10:15:45 reconciled: nothing to commit (already in history under another subject)
