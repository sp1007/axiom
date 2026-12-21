---
id: T790
title: E18.8 — Memory budget certification (milestone M2: final ADR-0064 budgets)
phase: P18-compiler-architecture-2-0
owner: axiom-qa
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T786, T787, T788, T789]
priority: 63
status: done
attempts: 1
paths: [tests/perf/memory, _workspaces/reports/T790-memory-certification.md]
locks: []
spec: [spec/decisions/ADR-0064-compiler-memory-budget-streaming-pipeline.md, spec/SPEC-76-performance-contract.md, spec/SPEC-20-selfhost.md]
covers: [REQ-OWNER-012]
started: 2026-12-21 21:20:30
finished: 2026-12-22 00:32:03
---
# T790 — E18.8 — Memory budget certification (milestone M2: final ADR-0064 budgets)

## Goal
ADR-0064 D2 milestone M2 and SPEC-76 AXS-MEM-002: certify the final budgets with fresh measurements and switch the
ratchet to the final caps, so v1.0 (T323) cannot ship above them.

## Scope
- Clean machine state (no other compile running), `-j 1`: B1-B7 three times each; median and spread in the
  certification report; compare with the 2026-12-17 numbers of ADR-0064 and with GCC/clang on the same machine
  (re-measure the ADR's reference TU).
- Set `caps.json` `active` = M2; baseline refreshed (ratchet down only).
- Any budget missed -> verdict BLOCKED with a fix task request for the architect (never a relaxed cap).

## Acceptance
- [ ] All B1-B7 within M2 caps (table with medians); memgate PASS with M2 active.
- [ ] Certification report with Vietnamese `## Tóm tắt` for the owner; `_workspaces/reports/T790-report.md` with exact `## Files changed`.

## Out of scope
- Editing `docs/` or `bootstrap/axiom0/` (frozen at `axiom0-frozen`).
- Generated selfhost bundles (harness-owned; never list them).

## Notes
Epic E18.8 (ADR-0064). Measure heavy compiles one at a time (`-j 1`) and state machine load in the report.

## Log
- 2026-12-17 created by architect (ADR-0064, owner request: compiler memory)
- 2026-12-21 21:20:30 started (attempt 1) T790-impl
- 2026-12-22 00:32:03 accepted by QA -> done
