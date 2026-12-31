---
id: T655x
title: E16.1 — CI still red at T655y (Windows hosted subset) on muse
phase: P16-targets-platforms
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T655y]
priority: 0
ci_fix: true
status: todo
attempts: 0
paths: [compiler/backend/session.ax, compiler/backend/verify_mc, compiler/target/isa, compiler/target/desc, compiler/abi/table, tests/mc/isa_table, tests/selfhost/backend, tests/selfhost/isel, tests/run/derive_bodies, tests/run/target_desc, tests/ci-hosted.list, tools/ci_hosted.py]
spec: [spec/SPEC-81-target-desc-isa-conformance.md]
covers: []
---

# T655x — CI still red at T655y

CI on branch `muse`: last green 9ebd0ff2 (T699a), first red f8bd9288
(T655), still red at a9bfacae (T655y, run 52861727656). Failed step
(via `ci_status.py`, 2026-12-31 07:56 +07, after the GitHub API rate
limit cleared): Windows x64 "Hosted test subset and architecture
check". Linux leg passed at a9bfacae. Actions logs are not readable
from here (401/403).

T655z fixed the verifier scalar-lane-insert rejection and T655y
removed u128/i128 types from the Windows bundle (Mask128), so the
Windows bootstrap now passes and the failure moved to the hosted
subset (`tests/ci-hosted.list` via `tools/ci_hosted.py`). Reproduce
locally as far as Linux allows: run the hosted subset selection,
archcheck, and the T655/T655z/T655y guard tests; inspect what is
Windows-only in the subset (tests/windows-only.list entries the Linux
leg skips) for expectations stale after T655/T655y (ISA table,
verifier, Mask128, target_desc). Fix the root cause — never weaken
the verifier, never remove tests/baselines/CI steps to get green;
stale expectations are updated preserving intent, with reasons in
the report. Add a guard test for the failure class.

Note: T559d and T599f are QA PASS and waiting; their accept is
blocked until CI is repaired. Do not touch their change sets.
