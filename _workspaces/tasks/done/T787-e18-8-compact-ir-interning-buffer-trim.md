---
id: T787
title: E18.8 — Compact IR and interning: 32-bit ids, shared strings/types, trimmed buffers (AXS-MEM-011)
phase: P18-compiler-architecture-2-0
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T784, T779]
priority: 60
status: done
attempts: 1
paths: [compiler/driver/pipeline.ax, compiler/hir/hir.ax, compiler/hir/lower.ax, compiler/mir/builder.ax, compiler/mir/mir.ax, compiler/types/types.ax, tests/perf/memory/baseline.json, tests/perf/memory/compact_ir]
locks: [compiler/driver/stages, compiler/syntax, compiler/hir, compiler/types, compiler/mir, compiler/kernel, tests/perf/memory]
spec: [spec/decisions/ADR-0064-compiler-memory-budget-streaming-pipeline.md, spec/SPEC-76-performance-contract.md]
covers: [REQ-OWNER-012]
started: 2026-12-20 23:12:19
finished: 2026-12-21 02:01:06
---
# T787 — E18.8 — Compact IR and interning: 32-bit ids, shared strings/types, trimmed buffers (AXS-MEM-011)

## Goal
ADR-0064 D2/D3, SPEC-76 AXS-MEM-011. After the lifetime work (T782-T784) the remaining peak is the size of the
structures that must be alive together. The 5.9k-line `intrinsic_ops` test needs ~75 KB/source line vs ~5-7 KB/line for
GCC/clang on this machine (ADR-0064 Context), so representation matters too.

## Scope
- Measure first: per structure type `count x sizeof` at the peak point of B3 and B5 (temporary instrumentation via
  `--mem-report` detail mode, kept behind a flag). Report the top 15.
- Fix the top items with the best bytes/effort ratio: pointer fields -> 32-bit typed ids where the node outlives a phase;
  duplicated strings/types -> interner; enum tags/flags narrowed; growable buffers trimmed to length at phase end;
  per-node side tables instead of rarely used fields.
- Locked dirs: move only the files you edit to `paths:` before `start`; behaviour-neutral (fixed point + run corpus).

## Acceptance
- [ ] Top-15 table before/after; B3 and B5 `heap_peak_bytes` reduced by >= 25 % vs the T784 baseline (or the report
  proves the remaining bytes are inherent and the architect amends ADR-0064 D2 before T790).
- [ ] Byte-identical outputs (fixed point both opt levels, run corpus native -O0/-O1); memgate PASS, baseline lowered.
- [ ] Full task gate passes in the snapshot; `_workspaces/reports/T787-report.md` with exact `## Files changed`.

## Out of scope
- Editing `docs/` or `bootstrap/axiom0/` (frozen at `axiom0-frozen`).
- Generated selfhost bundles (harness-owned; never list them).

## Notes
Epic E18.8 (ADR-0064). Measure heavy compiles one at a time (`-j 1`) and state machine load in the report.

## Log
- 2026-12-17 created by architect (ADR-0064, owner request: compiler memory)
- 2026-12-20 21:23:16 started (attempt 1) T787-impl
- 2026-12-20 22:59:04 requeue: HTTP 429 quota reached (resets in 12m) (infrastructure failure: attempt refunded)
- 2026-12-20 23:12:19 started (attempt 1) T787-impl
- 2026-12-21 02:01:06 accepted by QA -> done
