---
id: T559y
title: E14.2 — CI still red at T559z (Windows hosted subset) on muse
phase: P14-language-completeness
owner: axiom-frontend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T559z]
priority: 0
ci_fix: true
status: todo
attempts: 0
paths: [compiler/diag, tests/ui/derive, tests/ui/compiler_ends, tests/ci-hosted.list, tests/windows-only.list, tools/ci_hosted.py]
spec: []
covers: []
---

# T559y — CI still red at T559z

CI on branch `muse`: last green 422aa112 (T655x), red at 6f2e4c3d
(T559d, hosted subset both platforms), still red at f85721b4
(T559z, run 52909570325) — now only the Windows x64 "Hosted test
subset and architecture check" step fails; Linux passed. T559z
fixed the duplicated AX_TYPE_CYCLE/AX_DERIVE_CYCLE diagnostics
(4 ui/derive cycle tests). Actions logs are not readable from
here (401/403); ci_status.py is intermittently rate-limited.

Reproduce as far as Linux allows: run the Windows hosted subset
selection (`tests/ci-hosted.list`) with windows-only tests
included where the harness allows, archcheck, and inspect what
differs on Windows in the T599f/T559d/T559z change sets (new
tests, path separators, line endings in ui expectations, oracle
tests spawning the compiler). Fix the root cause — never drop
tests or weaken CI; stale expectations updated preserving
intent, reasons in the report.

Note: T563b, T654a, T682a are QA PASS and waiting; T656 is in
flight. Their accept is blocked until this fix is pushed. Do not
touch their change sets.
