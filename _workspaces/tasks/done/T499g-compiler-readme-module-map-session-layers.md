---
id: T499g
title: E12.6 — compiler/README.md module map, core vs session-layer rule, session-layer headers, README status/light clone
phase: P12-numeric-floating-point-simd
owner: axiom-stdlib
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: []
priority: 146
status: done
attempts: 1
paths: [compiler/README.md]
locks: [README.md, .gitignore, compiler/lexer/mod.ax, compiler/parser/mod.ax, compiler/typeck/mod.ax, compiler/resolve_hir/mod.ax, compiler/typeck_traits/mod.ax, compiler/kernel_source_diag/mod.ax, compiler/own_mir_verify/mod.ax, compiler/interp_opt/mod.ax, compiler/obj_link_driver/mod.ax]
spec: [spec/decisions/ADR-0054-external-review-remediation.md, spec/ROADMAP.md]
covers: []
started: 2026-12-04 11:09:10
finished: 2026-12-04 20:10:41
---
# T499g — Module map and session-layer naming rule (ADR-0054 D4, D2)

## Goal
A reader of the public repo understands the `compiler/` tree in minutes: which module is the algorithm (core), which is a
thin session/driver layer, in what order the pipeline runs them, and how to look inside each stage.

## Scope
1. `compiler/README.md`:
   - pipeline order (source → lex → parse → resolve → HIR → typeck/traits → THIR → own/cap → MIR build → drop → verify
     → interp | opt → LIR → x64 → obj → link), each with its module directory;
   - a module table — one row per directory under `compiler/`: role, main entry function, layer (from
     `tools/archcheck_rules.txt`), core or session layer;
   - the rule: a *core* module holds the algorithm and no driver state; a *session layer* (`lexer`, `parser`, `typeck`,
     `resolve_hir`, `typeck_traits`, `kernel_source_diag`, `own_mir_verify`, `interp_opt`, `obj_link_driver`) wires one
     core module into the driver session and re-exports it — list each pair;
   - "Looking inside": the `--emit=` views and `inspect` subcommands that exist today (check `axiomc --help`), the
     encoder cross-check against GNU as/objdump, `tools/build_axiomc.py`, `tools/axtest.py`; per-stage design notes link
     to the canonical spec (`spec/INDEX.md`).
2. Each session layer's `mod.ax` gets a header comment: `// Session layer of compiler.<core>: <one line>. The algorithm
   lives in compiler/<core>/ (see compiler/README.md).` — comments only, no code change.
3. Root `README.md`: link to `compiler/README.md` from "Repository Layout"; a short "Project status — what works today"
   paragraph (self-hosted axiomc on Windows x64, phases done per `spec/ROADMAP.md`, what is not there yet: Linux/other
   targets, optimizer 2.0, benchmarks); a "Light clone" hint `git clone --filter=blob:none <url>`.
4. `.gitignore`: ignore stray root scratch files (`/*.bak`, `/_qa_*.log`).

## Acceptance
- Every directory under `compiler/` appears in the module table (a small check in the report: list of dirs vs rows).
- The nine session-layer `mod.ax` files carry the header; selfhost fixed point unchanged (comments only) — taskgate.
- README links resolve to existing files.

## Out of scope
Renaming modules (rejected in ADR-0054 D4). Examples section (T499o). CI badge (T499f).

## Log
- 2026-12-04 11:09:10 started (attempt 1) axiom-stdlib
- 2026-12-04 20:10:41 accepted by QA -> done
