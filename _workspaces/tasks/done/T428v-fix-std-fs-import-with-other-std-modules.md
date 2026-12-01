---
id: T428v
title: Fix — `use std.fs...` together with other std modules gives AX_NAME_DUPLICATE on std/fs/fs.ax host imports (and `use std.fs.exists` alone is AX_NAME_UNRESOLVED_IMPORT)
phase: P11-concurrency-async
owner: axiom-frontend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: []
priority: 45
status: done
attempts: 1
paths: [tests/modules/std_fs_import]
locks: [compiler/resolve, std/fs/fs.ax]
spec: [spec/SPEC-02-grammar.md, spec/decisions/ADR-0006-bootstrap-forms-manifest-std-root.md]
covers: [REQ-MOD-003, REQ-MOD-064]
started: 2026-12-01 09:36:59
finished: 2026-12-01 16:43:26
---
# T428v — std.fs is importable next to any other std module

## Why
`_workspaces/reports/T428l-report.md` Follow-up 4: a program that imports `std.fs` items together with other std modules
gets `AX_NAME_DUPLICATE` on the host imports of `std/fs/fs.ax` (lines 6–7: `use std.core.host.read`,
`use std.core.host.write`); `fs.ax` also declares `pub fn read` (line 327) and `pub fn write` (line 358), so the module
both imports and defines `read`/`write`. The architect's check at HEAD e49ab731 (`axiomc2 check --std-root std`) of
`use std.fs.exists` + `fn main() -> i32 { if exists("x") { 1 } else { 0 } }` gives `AX_NAME_UNRESOLVED_IMPORT` at
`std.fs` even alone. Hypothesis: `std/fs/` is a directory namespace (`std.fs.async_file` is imported that way by
`tests/std/async/io/*`) and `std/fs/fs.ax` declares `module std.fs`, so the module and the directory collide.

## Scope
1. Minimise both failures and decide the root cause: resolver (module-vs-directory namespace, import-vs-item name
   collision rules of SPEC-02 / AXS-GRM) or std (`fs.ax` must alias its host imports, e.g. `use std.core.host.read as
   host_read`). Fix in the right place: the std side if the resolver behaves as specified (an item and an import with
   the same name in one module are a duplicate), the resolver if it does not. A std edit is limited to
   `std/fs/fs.ax`.
2. Tests in `tests/modules/std_fs_import/`: `use std.fs.<item>` alone, with `std.io` + `std.env` + `std.text.string`,
   and with `std.fs.async_file.AsyncFile`, each `check` clean and one `run` (interp + native, exact stdout).

## Acceptance
- [ ] New tests pass; `tests/std/**`, `tests/modules/**`, `tests/resolve/**`, `tests/ui/resolve/**` pass; stage-2 fixed
      point holds.
- [ ] Report names the root cause and the rule applied, with an exact `## Files changed`.

## Log
- 2026-11-30 created by architect (`_workspaces/reports/triage-2026-11-30-followups.md`)
- 2026-12-01 09:36:59 started (attempt 1) 
- 2026-12-01 16:43:26 accepted by QA -> done
