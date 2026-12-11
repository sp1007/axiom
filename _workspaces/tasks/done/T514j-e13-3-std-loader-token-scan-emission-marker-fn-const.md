---
id: T514j
title: E13.3 fix — on-demand std module loader scans raw source text (comments change loaded modules and symbol numbering); emission marker accepts only function constants
phase: P13-low-level-systems-unsafe-frees
owner: axiom-frontend
reviewer: axiom-qa
model: opus
gate_model: sonnet
depends: [T514a, T514b]
priority: 162
status: done
attempts: 1
paths: [tests/driver/std_loader_determinism, compiler/driver/pipeline.ax, compiler/driver/stages, tests/link/freestanding_reachability]
locks: []
spec: [spec/SPEC-52-freestanding-runtime-composition.md, spec/SPEC-01-lexical.md, spec/decisions/ADR-0058-returned-views-alloc-dispatch-panic-info.md, tasks/0788, 0257]
covers: [REQ-LNK-679, REQ-DRV-012]
started: 2026-12-11 08:57:57
finished: 2026-12-11 10:33:52
---
# T514j — Std loader driven by code, not comment text; emission marker hardening

## Goal
The set of std and host-provider modules that the driver loads on demand, and therefore the SymbolId/TypeId
numbering and the `--emit obj` bytes, depends only on the program's code. Text inside comments and inside
string/char literals has no effect. The std emission marker in `compiler/driver/pipeline.ax` treats a MIR
constant as a symbol reference only when it is a function constant. A future builtin that stores a TypeId in the
`sym` field therefore cannot bring back the T514a miscompile. These are the follow-ups of T514a (report §Follow-ups
1; QA §Follow-ups 1 and 2).

## Scope
- Loader: replace the raw-text scans in `compiler/driver/pipeline.ax` (`pipe_sv_contains_ident`,
  `pipe_sv_contains_bytes`, the `use std.` / `host.X` scans, `pipe_text_uses_atomic`,
  `pipe_text_mod_declares_item`, the prelude `poll` probe and similar) with scans over **code tokens**: identifier
  and keyword tokens and the `use` paths produced by the real lexer/parser (`compiler/syntax`). Do not write a
  second hand-written comment or string skipper: the real lexer already handles nested block comments, raw
  strings and escapes. Parsing each file's `use` items once and reusing them is acceptable and preferred where it
  fits. Apply the same rule to std files scanned transitively.
- The loader's decisions for code that does not change must stay the same. Every program that loads a module
  today because its **code** names it still loads it.
- Emission marker (`pipe_mark_body_std_refs` and its callers): mark a std symbol only from constants whose kind
  is a function constant (`MIR_CONST_FN`) or an explicit host-builtin symbol tag. Other constant kinds that carry
  an id in `sym` (TypeId-carrying builtins such as `needs_drop<T>` / `drop_in_place<T>` / `size_of<T>`) are never
  read as SymbolIds.
- If T499m has already split `pipeline.ax` into `compiler/driver/stages`, make the change where the code now
  lives (both paths are in `locks:`).

## Acceptance
- [ ] `tests/driver/std_loader_determinism`: for at least three programs (hosted `print`, an atomic user, a
  freestanding `@entry _start` image), each one compiled in two variants that differ only by comments that
  mention std items (`print`, `use std.future.trace_poll`, `host.print`, `AtomicU32`, `fence(`), plus one variant
  that differs only by such words inside a string literal that is never used. `--emit obj` must be byte-identical
  across the comment-only variants, and the set of loaded modules (driver dump or `--time-passes`/`-v` output, if
  available) must be identical across all variants. The test must fail on the current compiler: show this in the
  report with the pre-fix result.
- [ ] `tests/link/freestanding_reachability`: tighten the three `*_layout_*` / renamed-pool variants (T514a QA
  follow-up 2) so that they force `std.future` to load through code and shift TypeIds into the trace-function
  SymbolId range. Add one deterministic case that fails if the marker reads a TypeId from a non-function
  constant (revert-check described in the report). Also remove the "keep this header free of dotted library
  paths" warning from `foreign_box_drop_repro.ax`, because it no longer applies.
- [ ] No regression: `tests/link`, `tests/driver`, `tests/run/global_allocator`, `tests/std/freestanding_core`,
  the std/async groups and `tests/selfhost/bundles_current.test` pass in `build-snap-T514j` under `axiomc2.exe`;
  the per-task gate suite passes, including the selfhost `driver` group; `archcheck.py` is clean.
- [ ] Report `_workspaces/reports/T514j-report.md` with exact `## Files changed` and a list of the scans
  replaced.

## Out of scope
- Making module loading fully explicit (removing implicit on-demand std loading); this is a language/driver design
  change and not part of this fix.
- Incremental-compilation cache keys (E15/E18).

## Notes
- `compiler/driver/pipeline.ax` is locked by T514b (in gate) and owned by T499m (split). Keep the diff local to the
  loader and the marker.
- Determinism-by-source-semantics: comments are trivia (SPEC-01) and must not change the program; see tasks/0788 §566.46
  (REQ-LNK-679) and 0257 §34 (REQ-DRV-012).
- `bootstrap/axiom0` is frozen (ROADMAP R3). Canonical syntax: `=` only, `.` paths.

## Log
- 2026-12-09 created by architect (T514a report follow-up 1 + QA follow-ups 1-2; the marker hardening is folded in
  because both changes are in `pipeline.ax`)
- 2026-12-10 20:43:52 started (attempt 1) 
- 2026-12-10 21:45:59 requeue: restart: previous session ended (quota) (not charged: attempt refunded)
- 2026-12-10 21:46:21 started (attempt 1) T514j-impl
- 2026-12-11 00:18:53 requeue: previous session died mid-impl; continue from the files (not charged: attempt refunded)
- 2026-12-11 00:19:01 started (attempt 1) 
- 2026-12-11 08:57:24 requeue: 429 quota + server restart (infrastructure failure: attempt refunded)
- 2026-12-11 08:57:57 started (attempt 1) T514j-impl
- 2026-12-11 10:33:52 accepted by QA -> done
