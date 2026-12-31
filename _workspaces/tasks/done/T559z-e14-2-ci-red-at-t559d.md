---
id: T559z
title: E14.2 — CI red at T559d (hosted subset, both platforms) on muse
phase: P14-language-completeness
owner: axiom-frontend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T559d]
priority: 0
ci_fix: true
status: done
attempts: 1
paths: [compiler/diag, compiler/driver, compiler/resolve, compiler/kernel/arena.ax, tests/ui/compiler_ends, tests/ui/derive_imports, tests/run/derive_imports, tests/build/out_of_memory, tests/ci-hosted.list, tests/ci-hosted-linux.list, tools/ci_hosted.py]
spec: []
covers: []
started: 2026-12-31 04:55:59
finished: 2026-12-31 05:35:07
---

# T559z — CI red at T559d

CI on branch `muse`: last green 422aa112 (T655x, both platforms —
the KCFI fix worked), first red 6f2e4c3d (T559d, run 52895942475),
failed step "Hosted test subset and architecture check" on BOTH
Linux and Windows. fa2d050a (T599f) has no CI result of its own in
the readable window, so the cause is in T599f or T559d. Actions
logs are not readable from here (401/403).

Reproduce locally: clean snapshot of HEAD, run the hosted subsets
(`tools/ci_hosted.py --check` and the linux list run) and
archcheck; suspects are the new tests from T599f
(`tests/ui/compiler_ends`, `tests/build/out_of_memory`) and T559d
(`tests/run/derive_imports`, `tests/ui/derive_imports`) — e.g.
missing `exclude:` lines for slow tests, oracle tests spawning the
compiler in temp dirs without `--std-root`, or expectations that
only hold on one platform. Fix the root cause — never drop tests
or weaken CI to get green; stale expectations are updated
preserving intent, with reasons in the report. Add a guard where
the failure class allows.

Note: T563b and T654a are in flight / QA PASS and waiting; their
accept is blocked until this fix is pushed. Do not touch their
change sets.

## Log
- 2026-12-31 04:55:59 started (attempt 1) T559z-impl
- 2026-12-31 05:35:07 accepted by QA -> done
