---
id: T782
title: E18.8 — Function-at-a-time backend: per-function arena reset after encode (AXS-MEM-005)
phase: P18-compiler-architecture-2-0
owner: axiom-backend
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T781]
priority: 50
status: done
attempts: 1
paths: [compiler/backend, compiler/driver/pipeline.ax, tests/perf/memory]
locks: [compiler/driver/stages, compiler/kernel/arena.ax]
spec: [spec/decisions/ADR-0064-compiler-memory-budget-streaming-pipeline.md, spec/SPEC-76-performance-contract.md]
covers: [REQ-OWNER-012]
started: 2026-12-20 02:25:47
finished: 2026-12-20 08:02:39
---
# T782 — E18.8 — Function-at-a-time backend: per-function arena reset after encode (AXS-MEM-005)

## Goal
ADR-0064 D3/D4. In `driver_emit_objmodel_filtered_ex` every function is lowered with
`backend_lower_fn_to_mc_checked_hardened(mut_view(ctx.backend_arena), ...)`; its LIR, machine IR, frame layout and
regalloc data stay in `backend_arena` until the compiler exits, although only the emitted bytes, relocations and
symbols are used afterwards.

## Scope
- Split the backend memory: a persistent arena (constant tables `ctable`, symbols, placed slots, anything referenced
  by the object model or by later functions) and a per-function arena reset after the function is appended to the object
  model. Audit every allocation reachable from the per-function path (list it in the report) — anything needed later is
  copied out or moved to the persistent arena.
- Debug aid: an env var / `--debug` switch that poisons reset chunks (fills 0xDD) so a dangling use crashes
  deterministically in tests; run the selfhost backend groups with it once.
- Measure with `--mem-report` and `tools/memgate.py`; lower `tests/perf/memory/baseline.json` (ratchet).

## Acceptance
- [ ] Output byte-identical: fixed point (`build_axiomc.py --stage 3 --opt both`), run corpus native -O0/-O1, selfhost
  backend groups with poisoning on.
- [ ] Before/after table (B1-B5): self-build peak commit and `arenas` of the build phase; expected large drop in the
  `build` stage; baseline lowered in the change set; memgate PASS.
- [ ] Full task gate passes in the snapshot; `_workspaces/reports/T782-report.md` with exact `## Files changed`.

## Out of scope
- Editing `docs/` or `bootstrap/axiom0/` (frozen at `axiom0-frozen`).
- Generated selfhost bundles (harness-owned; never list them).

## Notes
Epic E18.8 (ADR-0064). Measure heavy compiles one at a time (`-j 1`) and state machine load in the report.

## Log
- 2026-12-17 created by architect (ADR-0064, owner request: compiler memory)
- 2026-12-20 02:25:47 started (attempt 1) T782-impl
- 2026-12-20 08:02:39 accepted by QA -> done
