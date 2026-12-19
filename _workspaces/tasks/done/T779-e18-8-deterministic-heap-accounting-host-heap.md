---
id: T779
title: E18.8 — Deterministic heap accounting in the host heap intrinsics (`heap_peak_bytes`) for `--mem-report`
phase: P18-compiler-architecture-2-0
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T778, T554, T577]
priority: 45
status: done
attempts: 1
paths: [compiler/lir/builder.ax, std/core/host.ax, tests/run/heap_stats, compiler/interp/oracle.ax, compiler/interp/value.ax, compiler/driver/pipeline.ax, std/sys/windows/heap.ax, tests/run/mem_report, compiler/types/check/items.ax, tests/selfhost/bundle_common.py, tests/perf/memory/baseline.json]
locks: [compiler/driver/stages, compiler/driver/perf_telemetry]
spec: [spec/decisions/ADR-0064-compiler-memory-budget-streaming-pipeline.md, spec/SPEC-76-performance-contract.md, spec/decisions/ADR-0002-oracle-host-interface.md]
covers: [REQ-OWNER-012]
started: 2026-12-19 18:44:45
finished: 2026-12-20 02:25:22
---
# T779 — E18.8 — Deterministic heap accounting in the host heap intrinsics (`heap_peak_bytes`) for `--mem-report`

## Goal
ADR-0064 D1: RSS is noisy; the ratchet needs a deterministic number. `heap_alloc`, `heap_realloc` and
`heap_free` carry sizes, so the hosted runtime can count live bytes exactly. This gives `heap_peak_bytes`, identical on
every run for the same compiler and input.

## Scope
- Native hosted runtime (the `heap_*` lowering in `compiler/lir/builder.ax`): global counters `live`, `peak`,
  `alloc_count`, `total_alloc` updated by alloc/realloc/free (realloc = size delta). Cost: a few instructions per call; no
  locking needed today if the runtime is single-threaded — otherwise atomic adds (state which).
- New host intrinsic `heap_stats() -> HeapStats` in `std/core/host.ax` (+ oracle implementation in `compiler/interp`
  returning the oracle's own exact counters; same semantics, ADR-0002).
- `--mem-report` lines gain `heap_live=<bytes> heap_peak=<bytes>` (slot left by T778); JSON `peak_mem` uses `heap_peak`.
- Tests `tests/run/heap_stats`: a program allocating/freeing known sizes prints exact counters in interp and native
  (differential, exact stdout); `--mem-report` on a fixed input gives the same `heap_peak` twice.
- Locked files edited (`compiler/interp/...`, `compiler/driver/pipeline.ax`, `perf_telemetry`): move them to `paths:`
  before `start` (locks are not snapshotted).

## Acceptance
- [ ] Exact counters in interp and native (differential test), `heap_peak` deterministic across 3 runs of the self-build
  (report table: self-build `heap_peak_bytes` vs peak commit).
- [ ] Self-build wall time change <= 2 % (report), fixed point holds; outputs byte-identical.
- [ ] `tests/perf/memory/baseline.json` gains `heap_peak_bytes` per workload (ratchet now uses it, T781 format).
- [ ] Full task gate passes in the snapshot; `_workspaces/reports/T779-report.md` with exact `## Files changed`.

## Out of scope
- Editing `docs/` or `bootstrap/axiom0/` (frozen at `axiom0-frozen`).
- Generated selfhost bundles (harness-owned; never list them).

## Notes
Epic E18.8 (ADR-0064). Measure heavy compiles one at a time (`-j 1`) and state machine load in the report.

## Log
- 2026-12-17 created by architect (ADR-0064, owner request: compiler memory)
- 2026-12-19 18:44:45 started (attempt 1) T779-impl
- 2026-12-20 02:25:22 accepted by QA -> done
