---
id: T788
title: E18.8 — `--low-memory` mode and `--max-memory <bytes>` with `AX_DRIVER_MEMORY_LIMIT` (AXS-MEM-007/008)
phase: P18-compiler-architecture-2-0
owner: axiom-frontend
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T784, T786, T779]
priority: 61
status: done
attempts: 1
paths: [compiler/driver/opts.ax, compiler/driver/pipeline.ax, compiler/diag/code.ax, compiler/diag/format.ax, compiler/diag/explain/mod.ax, tests/ui/mem_limit, tests/run/low_memory, tests/run/diag_ux2, tests/conformance/p19/e19_4_diagnostics_ai]
locks: [compiler/driver/stages, compiler/diag/explain, tests/perf/memory]
spec: [spec/decisions/ADR-0064-compiler-memory-budget-streaming-pipeline.md, spec/SPEC-76-performance-contract.md, spec/diagnostics.md, spec/SPEC-23-parallel-compilation.md]
covers: [REQ-OWNER-012, REQ-LNK-3132]
started: 2026-12-21 05:00:11
finished: 2026-12-21 06:59:51
---
# T788 — E18.8 — `--low-memory` mode and `--max-memory <bytes>` with `AX_DRIVER_MEMORY_LIMIT` (AXS-MEM-007/008)

## Goal
ADR-0064 D5. Small machines need a documented mode that trades speed for memory, and a deterministic limit
instead of an OS kill.

## Scope
- `--low-memory`: `--jobs 1` (SPEC-23 `MemoryBound`/`LowPower` policy), streaming link always, MIR released at -O1 with
  inline summaries only (no change of output at -O0; at -O1 output may differ only if the inliner lacks a body — document;
  prefer keeping output identical), smaller arena chunk size. Per-module compilation is T789.
- `--max-memory <bytes>` (also `K/M/G` suffixes): check `heap_peak_bytes` (T779) at each phase boundary and in the build
  loop every N functions; on excess emit `AX_DRIVER_MEMORY_LIMIT` (`data.stage`, `data.limit`, `data.current`), exit 1,
  no artifact. New code in `compiler/diag/code.ax` + message + `axiomc explain` entry (row already in `spec/diagnostics.md`).
- Tests: `tests/ui/mem_limit` (tiny limit -> exact diagnostic and stage; generous limit -> success), `tests/run/low_memory`
  (run corpus subset in `--low-memory`, exact stdout, same as default).

## Acceptance
- [ ] Diagnostic deterministic (same stage and numbers over 3 runs); explain entry; usage errors for bad values (`AX_DRIVER_USAGE`).
- [ ] Table: B1-B5 default vs `--low-memory` (peak, wall time).
- [ ] Default mode outputs byte-identical (fixed point); memgate PASS.
- [ ] Full task gate passes in the snapshot; `_workspaces/reports/T788-report.md` with exact `## Files changed`.

## Out of scope
- Editing `docs/` or `bootstrap/axiom0/` (frozen at `axiom0-frozen`).
- Generated selfhost bundles (harness-owned; never list them).

## Notes
Epic E18.8 (ADR-0064). Measure heavy compiles one at a time (`-j 1`) and state machine load in the report.

## Log
- 2026-12-17 created by architect (ADR-0064, owner request: compiler memory)
- 2026-12-21 05:00:11 started (attempt 1) T788-impl
- 2026-12-21 06:59:51 accepted by QA -> done
