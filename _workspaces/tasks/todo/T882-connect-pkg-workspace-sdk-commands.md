---
id: T882
title: E20.8 — Connect `axiomc pkg`, workspace, SDK, trust and registry commands
phase: P20-build-system-package-ecosystem
owner: axiom-stdlib
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T798d]
priority: 30
status: todo
attempts: 0
paths: [compiler/build/cache, compiler/build/graph, compiler/build/manifest, compiler/build/repro, compiler/build/sandbox, compiler/build/workspace, compiler/component/interface, compiler/component/verify, compiler/driver/opts.ax, compiler/driver/pipeline.ax, compiler/driver/pkg_cmd, compiler/driver/registry_cmd, compiler/driver/sdk_cmd, compiler/driver/trust_cmd, compiler/driver/workspace_cmd, compiler/obj_link_driver/mod.ax, compiler/pkg/distribution, compiler/pkg/resolver, compiler/pkg/semver, compiler/sdk/sysroot, compiler/sdk/toolchain, tools/reachcheck.allow, tests/tools/reachcheck]
spec: [_workspaces/reports/unreachable-modules/2027-01-01.txt]
---
# T882 — E20.8 — Connect `axiomc pkg`, workspace, SDK, trust and registry commands

## Goal
These modules are written and tested as separate programs, but nothing in the shipped `axiomc` reaches them by `use` from `compiler/obj_link_driver/main.ax` (T798d, `tools/reachcheck.py`). Connect them, or remove the ones an ADR decides against; do not leave a second, unused implementation beside the shipped one.

Modules owned by this task (remove each line from `tools/reachcheck.allow` in the same commit that connects or deletes it):
- `compiler/build/cache/mod.ax` (compiler.build.cache, 783 lines)
- `compiler/build/graph/mod.ax` (compiler.build.graph, 1390 lines)
- `compiler/build/manifest/mod.ax` (compiler.build.manifest, 2547 lines)
- `compiler/build/repro/mod.ax` (compiler.build.repro, 630 lines)
- `compiler/build/sandbox/mod.ax` (compiler.build.sandbox, 740 lines)
- `compiler/build/workspace/mod.ax` (compiler.build.workspace, 1753 lines)
- `compiler/component/interface/mod.ax` (compiler.component.interface, 599 lines)
- `compiler/component/verify/mod.ax` (compiler.component.verify, 514 lines)
- `compiler/driver/pkg_cmd/mod.ax` (compiler.driver.pkg_cmd, 780 lines)
- `compiler/driver/registry_cmd/mod.ax` (compiler.driver.registry_cmd, 672 lines)
- `compiler/driver/sdk_cmd/mod.ax` (compiler.driver.sdk_cmd, 835 lines)
- `compiler/driver/trust_cmd/mod.ax` (compiler.driver.trust_cmd, 787 lines)
- `compiler/driver/workspace_cmd/mod.ax` (compiler.driver.workspace_cmd, 920 lines)
- `compiler/pkg/distribution/mod.ax` (compiler.pkg.distribution, 778 lines)
- `compiler/pkg/resolver/mod.ax` (compiler.pkg.resolver, 3130 lines)
- `compiler/pkg/semver/mod.ax` (compiler.pkg.semver, 1351 lines)
- `compiler/sdk/sysroot/mod.ax` (compiler.sdk.sysroot, 886 lines)
- `compiler/sdk/toolchain/mod.ax` (compiler.sdk.toolchain, 584 lines)

## Scope
- Wire the modules into the real command/build path of `axiomc`. If all of it does not fit the self-build memory budget, a second executable (`axiom-tools`) is allowed only with the measured reason recorded in the report.
- Delete a module only with the decision and its test consequences recorded; a promised command is connected, not silently dropped.
- Keep `python3 tools/reachcheck.py` at exit 0 without re-adding a connected module to the allowlist.

## Acceptance
- [ ] Through the shipped program itself: each command performs one real operation on a small project through the shipped program (a second `axiom-tools` executable only with the memory reason recorded); a wrong input gives a proper error. A test that only builds a module as its own program is not evidence.
- [ ] `python3 tools/reachcheck.py` ends with 0 and no allowlist entry names a module above.
- [ ] Targeted tests plus smoke pass in the snapshot; self-build fixed point and memory are reported.
- [ ] Report `_workspaces/reports/T882-report.md` with exact `## Files changed`.

## Out of scope
- `docs/`, `bootstrap/axiom0/`. Closing a phase gate.

## Log
- 2027-01-01 created by T798d (unreachable-module list); gate T320 depends on it
