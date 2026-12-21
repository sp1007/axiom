---
id: T789
title: E18.8 — Per-module compilation in `--low-memory` and `build_axiomc.py --low-memory` (self-build <= 512 MB)
phase: P18-compiler-architecture-2-0
owner: axiom-frontend
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T788, T787]
priority: 62
status: done
attempts: 1
paths: [compiler/driver/pipeline.ax, tools/build_axiomc.py, tools/bootstrap.py, tests/build/low_memory, tests/smoke.list]
locks: [compiler/driver/stages, compiler/build, compiler/incremental, compiler/link, tests/perf/memory]
spec: [spec/decisions/ADR-0064-compiler-memory-budget-streaming-pipeline.md, spec/SPEC-76-performance-contract.md, spec/SPEC-27-separate-compilation-linker-v2.md, spec/SPEC-24-artifact-format-module-interfaces.md, spec/SPEC-20-selfhost.md]
covers: [REQ-OWNER-012]
started: 2026-12-21 07:00:33
finished: 2026-12-21 13:51:15
---
# T789 — E18.8 — Per-module compilation in `--low-memory` and `build_axiomc.py --low-memory` (self-build <= 512 MB)

## Goal
ADR-0064 D5 / B6: with `--low-memory` only one module's bodies are alive: modules are compiled in dependency order
through the SPEC-27 separate-compilation contract (per-module object + interface), and only interfaces of finished modules
stay in memory.

## Scope
- In `--low-memory`, the driver compiles module by module (dependency order) to in-memory or temporary objects with
  interfaces (`.axmi` contract, SPEC-24/27), releasing each module's AST/HIR/MIR/backend data before the next, then links
  (streaming). Generic instantiation across modules follows SPEC-27 (instances emitted in the instantiating module, COMDAT).
- `tools/build_axiomc.py --low-memory` builds the stages this way; fixed point stage2 == stage3 within this mode.
- `tests/build/low_memory`: a 3-module program builds identically-behaving in both modes (exact stdout).

## Acceptance
- [ ] B6 met: self-build `--low-memory` peak <= 512 MB, wall <= 2 x default (report table); fixed point in low-memory mode.
- [ ] Default mode unchanged (byte-identical fixed point); memgate PASS.
- [ ] Full task gate passes in the snapshot; `_workspaces/reports/T789-report.md` with exact `## Files changed`.

## Out of scope
- Editing `docs/` or `bootstrap/axiom0/` (frozen at `axiom0-frozen`).
- Generated selfhost bundles (harness-owned; never list them).

## Notes
Epic E18.8 (ADR-0064). Measure heavy compiles one at a time (`-j 1`) and state machine load in the report.

## Log
- 2026-12-17 created by architect (ADR-0064, owner request: compiler memory)
- 2026-12-21 07:00:33 started (attempt 1) T789-impl
- 2026-12-21 13:51:15 accepted by QA -> done
