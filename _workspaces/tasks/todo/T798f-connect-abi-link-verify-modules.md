---
id: T798f
title: E18.8 — Connect ABI, link-GC, vector-lowering and proof modules to `axiomc`
phase: P18-compiler-architecture-2-0
owner: axiom-backend
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T798d]
priority: 28
status: todo
attempts: 0
paths: [compiler/abi/compat_diff, compiler/abi/fingerprint, compiler/abi/stability, compiler/abi/table, compiler/driver/abi_cmd, compiler/driver/opts.ax, compiler/driver/pipeline.ax, compiler/link/gc, compiler/link/gc_icf, compiler/lir/vec_lower, compiler/obj_link_driver/mod.ax, compiler/types, compiler/verify/pass_contracts, compiler/verify/translation_val, tools/reachcheck.allow, tests/tools/reachcheck]
spec: [_workspaces/reports/unreachable-modules/2027-01-01.txt]
---
# T798f — E18.8 — Connect ABI, link-GC, vector-lowering and proof modules to `axiomc`

## Goal
These modules are written and tested as separate programs, but nothing in the shipped `axiomc` reaches them by `use` from `compiler/obj_link_driver/main.ax` (T798d, `tools/reachcheck.py`). Connect them, or remove the ones an ADR decides against; do not leave a second, unused implementation beside the shipped one.

Modules owned by this task (remove each line from `tools/reachcheck.allow` in the same commit that connects or deletes it):
- `compiler/abi/compat_diff/mod.ax` (compiler.abi.compat_diff, 1153 lines)
- `compiler/abi/fingerprint/mod.ax` (compiler.abi.fingerprint, 387 lines)
- `compiler/abi/stability/mod.ax` (compiler.abi.stability, 628 lines)
- `compiler/abi/table/mod.ax` (compiler.abi.table, 759 lines)
- `compiler/driver/abi_cmd/mod.ax` (compiler.driver.abi_cmd, 433 lines)
- `compiler/link/gc/mod.ax` (compiler.link.gc, 1798 lines)
- `compiler/link/gc_icf/mod.ax` (compiler.link.gc_icf, 1630 lines)
- `compiler/lir/vec_lower/mod.ax` (compiler.lir.vec_lower, 1282 lines)
- `compiler/types/specialize.ax` (compiler.types.specialize, 281 lines)
- `compiler/verify/pass_contracts/mod.ax` (compiler.verify.pass_contracts, 2509 lines)
- `compiler/verify/translation_val/mod.ax` (compiler.verify.translation_val, 1609 lines)

## Scope
- Wire the modules into the real command/build path of `axiomc`. If all of it does not fit the self-build memory budget, a second executable (`axiom-tools`) is allowed only with the measured reason recorded in the report.
- Delete a module only with the decision and its test consequences recorded; a promised command is connected, not silently dropped.
- Keep `python3 tools/reachcheck.py` at exit 0 without re-adding a connected module to the allowlist.

## Acceptance
- [ ] Through the shipped program itself: each kept module changes a real `axiomc` result (ABI report, section GC/ICF, vector lowering or certificate), or an ADR removes it; a wrong input gives a proper error. A test that only builds a module as its own program is not evidence.
- [ ] `python3 tools/reachcheck.py` ends with 0 and no allowlist entry names a module above.
- [ ] Targeted tests plus smoke pass in the snapshot; self-build fixed point and memory are reported.
- [ ] Report `_workspaces/reports/T798f-report.md` with exact `## Files changed`.

## Out of scope
- `docs/`, `bootstrap/axiom0/`. Closing a phase gate.

## Log
- 2027-01-01 created by T798d (unreachable-module list); gate T318a depends on it
