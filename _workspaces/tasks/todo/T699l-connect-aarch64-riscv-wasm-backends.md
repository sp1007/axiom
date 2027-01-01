---
id: T699l
title: E16.14 — Connect the AArch64, RISC-V and WebAssembly back ends to `axiomc`
phase: P16-targets-platforms
owner: axiom-backend
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T798d]
priority: 31
status: todo
attempts: 0
paths: [compiler/abi/aapcs64, compiler/abi/riscv64, compiler/abi/wasm32, compiler/driver/opts.ax, compiler/driver/pipeline.ax, compiler/link/elf_aarch64, compiler/obj/elf_aarch64, compiler/obj_link_driver/mod.ax, compiler/target/aarch64/encode, compiler/target/aarch64/isel, compiler/target/riscv64/isel, compiler/target/wasm32/isel, compiler/target/x64, compiler/target/x64/pic, tools/reachcheck.allow, tests/tools/reachcheck]
spec: [_workspaces/reports/unreachable-modules/2027-01-01.txt]
---
# T699l — E16.14 — Connect the AArch64, RISC-V and WebAssembly back ends to `axiomc`

## Goal
These modules are written and tested as separate programs, but nothing in the shipped `axiomc` reaches them by `use` from `compiler/obj_link_driver/main.ax` (T798d, `tools/reachcheck.py`). Connect them, or remove the ones an ADR decides against; do not leave a second, unused implementation beside the shipped one.

Modules owned by this task (remove each line from `tools/reachcheck.allow` in the same commit that connects or deletes it):
- `compiler/abi/aapcs64/mod.ax` (compiler.abi.aapcs64, 325 lines)
- `compiler/abi/riscv64/mod.ax` (compiler.abi.riscv64, 524 lines)
- `compiler/abi/wasm32/mod.ax` (compiler.abi.wasm32, 302 lines)
- `compiler/link/elf_aarch64/mod.ax` (compiler.link.elf_aarch64, 126 lines)
- `compiler/obj/elf_aarch64/mod.ax` (compiler.obj.elf_aarch64, 209 lines)
- `compiler/target/aarch64/encode/mod.ax` (compiler.target.aarch64.encode, 1022 lines)
- `compiler/target/aarch64/isel/mod.ax` (compiler.target.aarch64.isel, 1201 lines)
- `compiler/target/riscv64/isel/mod.ax` (compiler.target.riscv64.isel, 1303 lines)
- `compiler/target/wasm32/isel/mod.ax` (compiler.target.wasm32.isel, 1241 lines)
- `compiler/target/x64/mod.ax` (compiler.target.x64, 889 lines)
- `compiler/target/x64/pic/mod.ax` (compiler.target.x64.pic, 197 lines)

## Scope
- Wire the modules into the real command/build path of `axiomc`. If all of it does not fit the self-build memory budget, a second executable (`axiom-tools`) is allowed only with the measured reason recorded in the report.
- Delete a module only with the decision and its test consequences recorded; a promised command is connected, not silently dropped.
- Keep `python3 tools/reachcheck.py` at exit 0 without re-adding a connected module to the allowlist.

## Acceptance
- [ ] Through the shipped program itself: a real `axiomc build --target ...` for each kept target produces a checked object/executable through the shipped program; a wrong input gives a proper error. A test that only builds a module as its own program is not evidence.
- [ ] `python3 tools/reachcheck.py` ends with 0 and no allowlist entry names a module above.
- [ ] Targeted tests plus smoke pass in the snapshot; self-build fixed point and memory are reported.
- [ ] Report `_workspaces/reports/T699l-report.md` with exact `## Files changed`.

## Out of scope
- `docs/`, `bootstrap/axiom0/`. Closing a phase gate.

## Log
- 2027-01-01 created by T798d (unreachable-module list); gate T318a depends on it
