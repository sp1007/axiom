---
id: T783
title: E18.8 — Phase lifetimes: audit and release token/parse/resolve/THIR arenas after their last consumer (AXS-MEM-004)
phase: P18-compiler-architecture-2-0
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T782]
priority: 51
status: done
attempts: 1
paths: [compiler/driver/pipeline.ax, compiler/README.md, compiler/hir/hir.ax, compiler/hir/lower.ax, compiler/resolve/symtab.ax, compiler/types/types.ax, tests/perf/memory]
locks: [compiler/driver/stages, compiler/syntax, compiler/hir, compiler/resolve, compiler/types, compiler/kernel, tests/perf/memory]
spec: [spec/decisions/ADR-0064-compiler-memory-budget-streaming-pipeline.md, spec/SPEC-76-performance-contract.md, spec/SPEC-20-selfhost.md]
covers: [REQ-OWNER-012]
started: 2026-12-20 11:16:52
finished: 2026-12-20 14:04:21
---
# T783 — E18.8 — Phase lifetimes: audit and release token/parse/resolve/THIR arenas after their last consumer (AXS-MEM-004)

## Goal
ADR-0064 D3. `PipelineCtx` keeps `parse_arena`, `resolve_arena`, token caches (`PipeTokCache`), the AST and the
typeck temporaries alive until exit (destroyed only in the context teardown). For the 15 MB self-build these are
whole-program structures that no stage after MIR needs.

## Scope
- Lifetime audit first: table "structure -> arena -> producers -> last consumer -> pointers into it from later
  phases" (AST spans and names used by HIR, diagnostics and `--emit` paths, interner ownership, comptime evaluation,
  `ctm_cache`, reflection, LSP/fmt entry points that reuse the pipeline). Commit it in `compiler/README.md`
  (section "Memory lifetimes", ADR-0064 D3).
- Release each arena at its last consumer for the `build`/`check` paths (`arena_destroy`/`arena_reset`); data needed
  later is copied into longer-lived storage first. Entry points that need the AST later (fmt, lsp, inspect) keep it via
  an explicit flag, not by default.
- Poisoning of released chunks in debug runs (reuse T782's switch); run the selfhost groups once with it.
- Locked dirs (`compiler/syntax`, `hir`, `resolve`, `types`, `kernel`): move only the files you edit to `paths:` before
  `start`.

## Acceptance
- [ ] Lifetime table committed; every released arena has a test or selfhost group that exercises its last consumer.
- [ ] Output byte-identical (fixed point, run corpus native -O0/-O1, diagnostics goldens unchanged); poison run clean.
- [ ] Before/after table B1-B5 (per-stage `arenas`, peak commit); baseline lowered; memgate PASS.
- [ ] Full task gate passes in the snapshot; `_workspaces/reports/T783-report.md` with exact `## Files changed`.

## Out of scope
- Editing `docs/` or `bootstrap/axiom0/` (frozen at `axiom0-frozen`).
- Generated selfhost bundles (harness-owned; never list them).

## Notes
Epic E18.8 (ADR-0064). Measure heavy compiles one at a time (`-j 1`) and state machine load in the report.

## Log
- 2026-12-17 created by architect (ADR-0064, owner request: compiler memory)
- 2026-12-20 11:16:52 started (attempt 1) T783-impl
- 2026-12-20 14:04:21 accepted by QA -> done
