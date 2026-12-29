---
id: T313
title: Phase P13 gate — Low-level systems, unsafe, freestanding, security
phase: P13-low-level-systems-unsafe-frees
owner: axiom-qa
reviewer: axiom-architect
model: sonnet
gate_model: opus
depends: [T213, T500, T501, T502, T503, T504, T505, T506, T507, T508, T509, T510, T511, T512, T513, T514, T515, T516, T517, T518, T519, T520, T521, T522, T523, T524, T525, T526, T527, T528, T528a, T529, T530, T531, T532, T533, T534, T535, T536, T537, T538, T548a, T501b, T501c, T504c, T504d, T504g, T541a, T576, T577, T536a, T536b, T778, T780, T781, T584, T585, T586, T587, T528b, T528c, T528d, T528e, T528f, T534a]
priority: 11
status: done
attempts: 1
paths: [tests/conformance/p13, _workspaces/reports/phase-P13-review.md]
spec: [spec/ROADMAP.md]
covers: [REQ-SEC-123]
started: 2026-12-29 05:40:09
finished: 2026-12-29 13:10:26
---
# T313 — Phase P13 gate: Low-level systems, unsafe, freestanding, security

## Goal
Certify that phase P13 meets the exit criteria of every epic in `spec/ROADMAP.md` §3 and that all
requirements mapped to the phase are implemented.

## Scope
- Run the full suite on all targets supported at this point; run each epic's exit-criterion checks.
- `reqcov.py --phase P13-low-level-systems-unsafe-frees`: every requirement implemented or explicitly re-mapped (with note).
- Collect epic conformance results into `tests/conformance/p13` (index + missing cases added).
- Ask axiom-architect (via report Follow-ups) for the phase review items: spec drift, shortcuts to retire.

## Acceptance
- [ ] Every epic exit criterion demonstrated with commands and results in the QA report.
- [ ] Full suite green (gate rule: PASS or BLOCKED; only `xfail` entries for spec gaps with an ADR may remain); `reqcov.py --strict` and `harness_check.py` exit 0.
- [ ] Report `_workspaces/reports/T313-report.md` with exact `## Files changed`.

## Out of scope
- New features; fixes go to new tasks created by the architect.

## Notes
- Depends on the planning task T213, which adds every phase task as a dependency of this gate.

## Log
- 2026-10-06 02:31:20 covers += REQ-SEC-123 (metadata only)
- 2026-11-22 depends += T537, T538 (architect, triage-1122)
- 2026-12-03 depends += T548a, T501b, T501c, T504c (architect, T311 gate review follow-ups; ADR-0053)
- 2026-12-05 depends += T504d, T504g (architect, T504d; ADR-0055)
- 2026-12-17 depends += T536a, T536b (architect, T536 unblock; ADR-0063)
- 2026-12-18 depends += T584, T585, T586, T587 (architect, T577 follow-ups: native Box.dll under unwind, per-thread panic payload, uncaught thread panic containment, interp 8-byte thread ctx)
- 2026-12-17 architect: depends += T778, T780, T781 (ADR-0064, E18.8 compiler memory)
- 2026-12-22 depends += T528a (architect, unblock-T528; ADR-0065)
- 2026-12-23 architect (arch-followups-1223): depends += T528b, T528c, T528d (E13.6 follow-ups of T528a)
- 2026-12-26 orchestrator: priority -> 17 (owner request: close near-complete P13 phase early)
- 2026-12-29 05:40:09 started (attempt 1) T313-impl
- 2026-12-29 13:10:26 accepted by QA -> done
