---
id: T778
title: E18.8 — `--mem-report`: per-stage arena bytes and process peak memory (SPEC-76 §4/§5a)
phase: P18-compiler-architecture-2-0
owner: axiom-frontend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: []
priority: 31
status: done
attempts: 1
paths: [compiler/driver/opts.ax, compiler/driver/pipeline.ax, compiler/driver/perf_telemetry, std/process/memory.ax, tests/run/mem_report]
locks: [compiler/driver/stages, tools/affected_map.txt]
spec: [spec/decisions/ADR-0064-compiler-memory-budget-streaming-pipeline.md, spec/SPEC-76-performance-contract.md]
covers: [REQ-OWNER-012]
started: 2026-12-18 01:13:49
finished: 2026-12-19 17:26:23
---
# T778 — E18.8 — `--mem-report`: per-stage arena bytes and process peak memory (SPEC-76 §4/§5a)

## Goal
ADR-0064 D5/D6, SPEC-76 AXS-MEM-001: memory must be visible before it can be budgeted. `--time-passes`
reports time only although SPEC-76 §4 specifies `peak_arena_bytes` / `peak_mem`. This task adds `--mem-report` and fills
those fields, so later E18.8 tasks can show before/after tables and the T781 ratchet has a source.

## Scope
- `std/process/memory.ax` (new): `process_memory_info() -> ProcessMemoryInfo { working_set, peak_working_set,
  private_bytes, peak_private_bytes }` through kernel32 `K32GetProcessMemoryInfo` (FFI per SPEC-50; host-intrinsic or
  0 values under the oracle, documented).
- Driver option `--mem-report` (`compiler/driver/opts.ax`): after every stage of `pipeline.ax` (and the build sub-phases
  already timed by `bt_add`: mir, lir/encode, objfin, link/write) print
  `mem: <stage> arenas=<bytes> ws_peak=<MB> commit_peak=<MB>` where `arenas` = sum of `arena_bytes_requested` of the
  `PipelineCtx` arenas (`parse`, `resolve`, `hir`, `mir`, `backend`) plus the other arenas the context owns (list them);
  a final `mem: total ...` line. Deterministic fields first. The `heap_live`/`heap_peak` fields are added by T779 —
  leave a clearly named slot.
- With `--time-passes --json`, fill `peak_arena_bytes` per stage and `peak_mem` overall (SPEC-76 §4 schema).
- Output goes where `--time-passes` output goes; without the flag nothing changes (byte-identical outputs, no extra syscalls).
- Tests in `tests/run/mem_report`: hello program with `--mem-report` — every stage line present in order, `arenas` of
  a fixed input equal across two runs (determinism), `ws_peak` > 0 natively; JSON form parses and contains the fields.
- Baseline table in the report: the ADR-0064 corpus (hello, `examples/json_fmt`, `tests/run/numeric/intrinsic_ops.ax`,
  `tools/gen_large.py --lines 10000 --seed 1`) and one self-build (`axiomc2 -> axiomc3`) with per-stage `arenas` and peaks.
  Run heavy compiles one at a time (`-j 1`).

## Acceptance
- [ ] `--mem-report` prints one line per stage and build sub-phase plus `total`; `arenas` deterministic (two runs equal);
  JSON fields per SPEC-76 §4 present; tests with exact structural checks (no exit-0-only checks).
- [ ] Without the flag, compiler output is byte-identical (fixed point `build_axiomc.py --stage 3 --opt both`).
- [ ] Report has the per-stage baseline table for the 5 workloads above, showing which arenas dominate the 5 GB self-build.
- [ ] Full task gate passes in the snapshot; `_workspaces/reports/T778-report.md` with exact `## Files changed`.

## Out of scope
- Editing `docs/` or `bootstrap/axiom0/` (frozen at `axiom0-frozen`).
- Generated selfhost bundles (harness-owned; never list them).

## Notes
Epic E18.8 (ADR-0064). Measure heavy compiles one at a time (`-j 1`) and state machine load in the report.

## Log
- 2026-12-17 created by architect (ADR-0064, owner request: compiler memory)
- 2026-12-18 01:13:49 started (attempt 1) 
- 2026-12-19 17:26:23 accepted by QA -> done
