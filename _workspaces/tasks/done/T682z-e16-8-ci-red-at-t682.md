---
id: T682z
title: E16.8 — CI red at T682 (@cfg evaluator) on muse, still red at T652
phase: P16
owner: axiom-frontend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T682]
priority: 0
ci_fix: true
status: done
attempts: 1
paths: [tests/driver/default_target, tests/ui/linux_target]
spec: []
covers: []
started: 2026-12-30 19:11:41
finished: 2026-12-30 19:58:24
---
# T682z — CI red at T682

CI on branch `muse`: last green 289dd03d (T654z), first red fa62486c (T682,
run 52782712429), still red d64f0a55 (T652, run 52787289116). Seen via
`taskctl accept` output 2026-12-31; `ci_status.py` itself is rate-limited
(403) so the failed step/job is not yet known, and Actions logs are not
readable from here. T682 passed the full local Linux taskgate in QA, so
suspect a Windows leg (frozen axiom0 bootstrap type inference on new
compiler code — e.g. unannotated pointer bindings in `compiler/hir/cfg` /
`compiler/syntax/parse.ax` — or a hosted-subset test that behaves
differently on Windows) or a clean-copy/no-seed difference.

Reproduce locally first (clean copy, no seed/cache; axiom0 parse check;
hosted subset via ci_hosted), fix the root cause, add a guard so the same
class fails locally. Do not weaken tests, baselines or CI.

## Acceptance
- [ ] Failing CI step/job identified (or reproduced locally) and root cause fixed without weakening tests.
- [ ] Targeted + smoke + archcheck green; axiom0 parse check OK.
- [ ] Guard added for the failure class where feasible.

## Log
- 2026-12-30 19:11:41 started (attempt 1) T682z-impl
- 2026-12-31 architect: paths narrowed to the two test dirs actually changed (root cause was a stale windows-only test expectation; broad paths swept in dirty T599f/T655 files and broke the accept snapshot bundle regen).
- 2026-12-30 19:58:24 accepted by QA -> done
