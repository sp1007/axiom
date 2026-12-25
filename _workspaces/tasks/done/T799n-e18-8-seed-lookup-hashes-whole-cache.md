---
id: T799n
title: E18.8 — The build reads the whole compiler cache to pick a seed; the test runner accepts a list that matches nothing
phase: P18-compiler-architecture-2-0
owner: axiom-qa
reviewer: axiom-architect
model: sonnet
gate_model: opus
depends: [T799h]
priority: 10
status: done
attempts: 1
paths: [tools/bootstrap.py, tools/axtest.py, tools/taskgate.py, tests/tools, tools/tests/build_axiomc, tools/tests/axtest, tools/tests/taskgate]
spec: [spec/SPEC-76-performance-contract.md]
covers: [REQ-OWNER-014]
started: 2026-12-25 02:02:39
finished: 2026-12-25 08:51:43
---
# T799n — E18.8 — The build reads the whole compiler cache to pick a seed; the test runner accepts a list that matches nothing

## Goal
A build that finds no exact cache hit must not read gigabytes before it starts. `resolve_seed_compiler` (`tools/bootstrap.py`, about line 1068) validates every cached stage-2 compiler (`_valid_cached_stage2_manifest` hashes the binary) and only then picks one:
about 7 GB and about 15 minutes in one run (QA of T799h), with the shared build lock held.

## Scope
1. Rank the candidates by what is cheap (manifest contents, size, modification time) in exactly the present order, then hash only the best one; if it is not valid, go on with the next. The chosen seed is the same as today in every case, and no binary is used without its hash check.
   Look for other places in `tools/bootstrap.py` and `tools/build_axiomc.py` that hash or read the whole cache (store, eviction, reuse check) and treat them the same way.
2. `tools/axtest.py --id-file` (also with a filter) with no matching test exits 0 with `TOTAL 0`: make it an error with a clear message, unless a caller really relies on it (`taskgate`, `fullrun`: check and handle that caller explicitly).

3. `tools/taskgate.py` without `--compiler` silently tests the frozen axiom0: use `build/axiomc2` of its root, else stop with a clear message; print the compiler used.

## Acceptance
- [ ] Time to pick a seed before and after with the real cache directory, and how many bytes were hashed; after: at most the binaries that were tried.
- [ ] Tests: same choice as the old code for a set of made-up caches (exact hit, HEAD match, newest, `O1` preferred, low memory, broken manifest, wrong size, wrong hash, foreign host names, empty); a corrupted best candidate is refused and the next one used.
- [ ] Tests for the empty selection of `axtest`.
- [ ] One real build: `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`. Task gate passes; report `_workspaces/reports/T799n-report.md` with exact `## Files changed`.

## Log
- 2026-12-25 created by orchestrator (found by the QA of T799h)
- 2026-12-25 02:02:39 started (attempt 1) T799n-impl
- 2026-12-25 orchestrator: tools/tests/build_axiomc and tools/tests/axtest added to paths (the existing unit tests are there)
- 2026-12-25 orchestrator: scope 3 and tools/taskgate.py added
- 2026-12-25 orchestrator: tools/tests/taskgate added to paths
- 2026-12-25 08:51:43 accepted by QA -> done
