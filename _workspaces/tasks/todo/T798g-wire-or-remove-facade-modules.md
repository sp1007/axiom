---
id: T798g
title: E18.8 — Wire or remove the unreachable facade and peephole modules
phase: P18-compiler-architecture-2-0
owner: axiom-architect
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T798d]
priority: 29
status: todo
attempts: 0
paths: [compiler/abi, compiler/backend, compiler/backend/peephole, compiler/diag, compiler/driver, compiler/driver/opts.ax, compiler/driver/pipeline.ax, compiler/elf, compiler/hir, compiler/interp_opt, compiler/kernel, compiler/kernel_source_diag, compiler/lex, compiler/lexer, compiler/link, compiler/lir, compiler/mir, compiler/obj, compiler/obj_link_driver/mod.ax, compiler/own, compiler/own_mir_verify, compiler/parser, compiler/resolve, compiler/resolve_hir, compiler/source, compiler/traits, compiler/typeck, compiler/typeck_traits, compiler/types, compiler/verify, tools/reachcheck.allow, tests/tools/reachcheck]
spec: [_workspaces/reports/unreachable-modules/2027-01-01.txt]
---
# T798g — E18.8 — Wire or remove the unreachable facade and peephole modules

## Goal
These modules are written and tested as separate programs, but nothing in the shipped `axiomc` reaches them by `use` from `compiler/obj_link_driver/main.ax` (T798d, `tools/reachcheck.py`). Connect them, or remove the ones an ADR decides against; do not leave a second, unused implementation beside the shipped one.

Modules owned by this task (remove each line from `tools/reachcheck.allow` in the same commit that connects or deletes it):
- `compiler/abi/mod.ax` (compiler.abi, 124 lines)
- `compiler/backend/mod.ax` (compiler.backend, 76 lines)
- `compiler/backend/peephole/mod.ax` (compiler.backend.peephole, 13 lines)
- `compiler/backend/peephole/peephole.ax` (compiler.backend.peephole.peephole, 19 lines)
- `compiler/diag/mod.ax` (compiler.diag, 45 lines)
- `compiler/driver/mod.ax` (compiler.driver, 164 lines)
- `compiler/elf/mod.ax` (compiler.elf, 11 lines)
- `compiler/hir/mod.ax` (compiler.hir, 56 lines)
- `compiler/interp_opt/mod.ax` (compiler.interp_opt, 20 lines)
- `compiler/kernel/dynarray.ax` (compiler.kernel.dynarray, 193 lines)
- `compiler/kernel/mod.ax` (compiler.kernel.mod, 113 lines)
- `compiler/kernel_source_diag/mod.ax` (compiler.kernel_source_diag.mod, 70 lines)
- `compiler/lex/mod.ax` (compiler.lex, 47 lines)
- `compiler/lexer/mod.ax` (compiler.lexer.mod, 30 lines)
- `compiler/link/mod.ax` (compiler.link, 281 lines)
- `compiler/lir/mod.ax` (compiler.lir, 286 lines)
- `compiler/mir/mod.ax` (compiler.mir, 191 lines)
- `compiler/obj/mod.ax` (compiler.obj, 225 lines)
- `compiler/own/mod.ax` (compiler.own, 60 lines)
- `compiler/own_mir_verify/mod.ax` (compiler.own_mir_verify, 55 lines)
- `compiler/parser/mod.ax` (compiler.parser.mod, 137 lines)
- `compiler/resolve/mod.ax` (compiler.resolve, 31 lines)
- `compiler/resolve_hir/mod.ax` (compiler.resolve_hir, 16 lines)
- `compiler/source/mod.ax` (compiler.source, 21 lines)
- `compiler/traits/mod.ax` (compiler.traits, 53 lines)
- `compiler/typeck/mod.ax` (compiler.typeck, 9 lines)
- `compiler/typeck_traits/mod.ax` (compiler.typeck_traits, 8 lines)
- `compiler/types/mod.ax` (compiler.types, 317 lines)
- `compiler/verify/mod.ax` (compiler.verify, 20 lines)

## Scope
- Wire the modules into the real command/build path of `axiomc`. If all of it does not fit the self-build memory budget, a second executable (`axiom-tools`) is allowed only with the measured reason recorded in the report.
- Delete a module only with the decision and its test consequences recorded; a promised command is connected, not silently dropped.
- Keep `python3 tools/reachcheck.py` at exit 0 without re-adding a connected module to the allowlist.

## Acceptance
- [ ] Through the shipped program itself: every facade is either used by the shipped compiler or deleted; the peephole pass either runs in `axiomc build` or is deleted with its tests; a wrong input gives a proper error. A test that only builds a module as its own program is not evidence.
- [ ] `python3 tools/reachcheck.py` ends with 0 and no allowlist entry names a module above.
- [ ] Targeted tests plus smoke pass in the snapshot; self-build fixed point and memory are reported.
- [ ] Report `_workspaces/reports/T798g-report.md` with exact `## Files changed`.

## Out of scope
- `docs/`, `bootstrap/axiom0/`. Closing a phase gate.

## Log
- 2027-01-01 created by T798d (unreachable-module list); gate T318a depends on it
