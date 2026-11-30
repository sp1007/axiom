---
id: T449e
title: Fix — build_axiomc.py can build a Debug axiom0 while its manifest says Release (build dir first configured by the QA gcc cmake command), so stage 1 overflows the stack
phase: P11-concurrency-async
owner: axiom-qa
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: []
priority: 30
status: done
attempts: 1
paths: [tools/build_axiomc.py, tools/tests/build_axiomc]
locks: [tools/bootstrap.py]
spec: [spec/SPEC-20-selfhost.md]
covers: [REQ-TST-072, REQ-BLD-028]
started: 2026-11-30 21:56:07
finished: 2026-11-30 22:24:34
---
# T449e — The axiom0 manifest never lies about the build type

## Why
`_workspaces/reports/T428l-qa.md` Follow-up 3. When `build/` was first configured by the QA-protocol command
`cmake -S bootstrap/axiom0 -B build -G Ninja -DCMAKE_C_COMPILER=gcc` (no build type → Debug), `ensure_stage0` in
`tools/build_axiomc.py` later re-configures with `-DCMAKE_C_COMPILER=clang -DCMAKE_BUILD_TYPE=Release`. Changing the
compiler makes CMake wipe and re-run its cache, and the build ended up Debug, yet `bootstrap.write_manifest` recorded
`build_type: Release`. The Debug axiom0 (2 MB stack) overflows (0xC00000FD) while compiling the compiler bundle, which
looks like a compiler regression; deleting `build/CMakeCache.txt`, `build/CMakeFiles` and `axiom0.exe` fixed it.

## Scope
1. Before configuring, if `<out>/CMakeCache.txt` exists and its `CMAKE_C_COMPILER` or `CMAKE_BUILD_TYPE` differs from the
   requested ones, delete `CMakeCache.txt` and `CMakeFiles/` (clean configure).
2. After the build and before `write_manifest`, read `CMAKE_BUILD_TYPE` (and the compiler) back from the cache; if they
   differ from what the manifest would record, fail loudly (`RuntimeError` naming both values) — never write a manifest
   that disagrees with the binary.
3. Unit tests in `tools/tests/build_axiomc` (with a stub cmake as the existing tests do): pre-existing gcc/Debug cache →
   clean reconfigure; a cache that stays Debug after configure → error, no manifest.
4. Update the QA protocol note only if needed: say in the report whether `.claude/agents/axiom-qa.md`'s gcc warning
   build should use a separate build dir (the architect applies that edit; this task does not touch `.claude/`).

## Acceptance
- [ ] `python tools/tests/build_axiomc/run_selftests.py` (or the directory's runner) passes, including the new cases.
- [ ] Reproduction: configure a scratch build dir with the gcc command, then `build_axiomc.py --out <dir> --stage 2`
      → Release axiom0 (cache says Release), stage 1 OK.
- [ ] Report with an exact `## Files changed`.

## Log
- 2026-11-30 created by architect (`_workspaces/reports/triage-2026-11-30-followups.md`)
- 2026-11-30 21:56:07 started (attempt 1) T449e-impl
- 2026-11-30 22:24:34 accepted by QA -> done
