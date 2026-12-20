---
id: T784
title: E18.8 — Release MIR bodies after codegen (callee-first, remaining-caller count), cap the comptime cache; milestone M1 (self-build <= 2 GB)
phase: P18-compiler-architecture-2-0
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T782, T783]
priority: 52
status: done
attempts: 1
paths: [compiler/driver/pipeline.ax, compiler/driver/ctm_cache.ax, compiler/opt/mod.ax, tests/perf/memory/caps.json, tests/perf/memory/baseline.json, tests/perf/memory/mir_release]
locks: [compiler/driver/stages, compiler/mir, compiler/opt, tests/perf/memory]
spec: [spec/decisions/ADR-0064-compiler-memory-budget-streaming-pipeline.md, spec/SPEC-76-performance-contract.md, spec/SPEC-20-selfhost.md, spec/SPEC-73-inlining-specialization-devirt.md]
covers: [REQ-OWNER-012]
started: 2026-12-20 14:05:16
finished: 2026-12-20 17:55:04
---
# T784 — E18.8 — Release MIR bodies after codegen (callee-first, remaining-caller count), cap the comptime cache; milestone M1 (self-build <= 2 GB)

## Goal
ADR-0064 D3, SPEC-76 AXS-MEM-004/012. The build phase collects all MIR bodies (`bodies_buf`) before codegen and
keeps them, plus `mir_arena`, until exit. Milestone M1 of ADR-0064 D2: axiomc self-build <= 2 GB peak, 5.9k-line
`intrinsic_ops` <= 256 MB.

## Scope
- MIR bodies get their own release unit (per-body arena or free list) instead of one shared `mir_arena` for bodies.
- Codegen order callee-first (the existing `order_buf`); a body is released when it is emitted and its remaining-caller
  count (inliner consumers, SPEC-73) is zero. Inliner reads only bodies still alive; results unchanged.
- `compiler/driver/ctm_cache.ax`: byte cap (default 64 MB, LRU by deterministic access counter, results unchanged);
  `--mem-report` shows cache bytes.
- If M1 is not reached after this, the report names the top retained structures (from `--mem-report`/T779 counters)
  and the architect files follow-ups before T316 (no relaxed acceptance).
- Set `tests/perf/memory/caps.json` `active` = M1.

## Acceptance
- [ ] Output byte-identical (fixed point both opt levels, run corpus native -O0/-O1, opt goldens).
- [ ] M1 met: self-build peak commit <= 2 GB, B3 <= 256 MB; memgate with caps M1 PASS; baseline lowered.
- [ ] Before/after table B1-B5 covering T782-T784 cumulatively.
- [ ] Full task gate passes in the snapshot; `_workspaces/reports/T784-report.md` with exact `## Files changed`.

## Out of scope
- Editing `docs/` or `bootstrap/axiom0/` (frozen at `axiom0-frozen`).
- Generated selfhost bundles (harness-owned; never list them).

## Notes
Epic E18.8 (ADR-0064). Measure heavy compiles one at a time (`-j 1`) and state machine load in the report.

## Log
- 2026-12-17 created by architect (ADR-0064, owner request: compiler memory)
- 2026-12-20 14:05:16 started (attempt 1) T784-impl
- 2026-12-20 17:55:04 accepted by QA -> done
