---
id: T654b
title: E16.1 — CI red on Windows at T654a (hosted subset) on muse
phase: P16-targets-platforms
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T654a]
priority: 0
ci_fix: true
status: done
attempts: 1
paths: [compiler/abi/table, tests/run/target_desc, tests/ci-hosted.list, tools/ci_hosted.py, tools/axtest.py, tests/ui/cfg]
spec: [spec/SPEC-81-target-desc-isa-conformance.md]
covers: []
started: 2026-12-31 08:30:07
finished: 2026-12-31 09:19:08
---

# T654b — CI red on Windows at T654a

## Goal
CI on branch `muse`: last green 702ceb84 (T559y), red at e782cfce
(T654a, run 52919032684), Windows x64 "Hosted test subset and
architecture check". `main` was also red at 76567284 with no
compiler code change, so this may be a flaky test. After the merge
of origin/main (bcad7959, includes "ci: name the failed tests in
public annotations") was pushed, `ci_status.py --branch muse`
prints the failed test names from annotations once that run
finishes a job.

## Scope
- Read the failed test name(s) via `ci_status.py --branch muse`
  (retry sparingly; GitHub API rate limits). Reproduce locally as
  far as Linux allows; hunt the flake cause (timing, parallelism,
  shared temp state, host-tool dependence) if it does not
  reproduce deterministically.
- Fix the root cause. Never drop the test, never widen a timeout,
  never rerun CI until green as the fix.

## Acceptance
- [ ] Root cause named with evidence; fix in paths, guard test or
      determinism proof for the failure class.
- [ ] Report `_workspaces/reports/T654b-report.md` with exact
      `## Files changed`.

## Out of scope
- `docs/`, `bootstrap/axiom0/`.

## Log
- 2026-12-31 created on owner instruction after review
  review-muse-2026-12-31b
- 2026-12-31 08:30:07 started (attempt 1) T654b-impl

- 2026-12-31 architect: paths extended tests/ui/cfg per BLOCKED round 0 (host-dependent cfg test).
- 2026-12-31 09:19:08 accepted by QA -> done
