---
id: T314
title: Phase P14 gate — Comptime 2.0, reflection, generators
phase: P14-comptime-2-0-reflection-genera
owner: axiom-qa
reviewer: axiom-architect
model: sonnet
gate_model: opus
depends: [T214, T058, T550, T551, T552, T553, T554, T555, T556, T557, T558, T559, T560, T561, T562, T563, T563a, T564, T565, T566, T567, T568, T569, T570, T571, T572, T573, T574, T578, T579, T580, T581, T582, T583, T778, T780, T781, T558a, T558b, T558c, T559a, T793, T794, T588, T589, T590, T591, T592, T593, T594, T595, T596, T597, T598, T599, T558d, T558e, T559b, T599a, T599b, T558f, T558g, T596a, T558h, T559c, T558i, T558j, T558k, T599c, T558l, T558m, T558n, T558o, T558p, T558q, T558r, T558s, T558w, T599d, T599e, T599f, T599g, T599h, T799o, T559d, T588a, T588b, T588c]
priority: 314
status: todo
attempts: 0
paths: [tests/conformance/p14, _workspaces/reports/phase-P14-review.md]
spec: [spec/ROADMAP.md]
covers: [REQ-CTM-048, REQ-CTM-049]
---
# T314 — Phase P14 gate: Comptime 2.0, reflection, generators

## Goal
Certify that phase P14 meets the exit criteria of every epic in `spec/ROADMAP.md` §3 and that all
requirements mapped to the phase are implemented.

## Scope
- Run the full suite on all targets supported at this point; run each epic's exit-criterion checks.
- `reqcov.py --phase P14-comptime-2-0-reflection-genera`: every requirement implemented or explicitly re-mapped (with note).
- Collect epic conformance results into `tests/conformance/p14` (index + missing cases added).
- Ask axiom-architect (via report Follow-ups) for the phase review items: spec drift, shortcuts to retire.

## Acceptance
- [ ] Every epic exit criterion demonstrated with commands and results in the QA report.
- [ ] Full suite green (gate rule: PASS or BLOCKED; only `xfail` entries for spec gaps with an ADR may remain); `reqcov.py --strict` and `harness_check.py` exit 0.
- [ ] Report `_workspaces/reports/T314-report.md` with exact `## Files changed`.

## Out of scope
- New features; fixes go to new tasks created by the architect.

## Notes
- Depends on the planning task T214, which adds every phase task as a dependency of this gate.

## Log
- 2026-10-06 02:23:56 covers += REQ-CTM-048, REQ-CTM-049 (metadata only)
- 2026-11-03 02:25:00 wired P14 tasks (T058, T550-T572) into depends in T214
- 2026-12-17 depends += T578, T579, T580, T581 (T553 follow-ups: production comptime cache REQ-CTM-041, `if comptime`, PE gaps; ADR-0062)
- 2026-12-17 depends += T582 (formatter keeps the `if comptime` marker; T580 QA F1)
- 2026-12-17 depends += T583 (architect, unblock-T554: view fields in lifted aggregates)
- 2026-12-17 architect: depends += T778, T780, T781 (ADR-0064, E18.8 compiler memory)
- 2026-12-22 architect (unblock-T558 cycle 2, ADR-0066): depends += T558a, T558b, T558c, T559a (ADR-0066), T793, T794 (compiler memory)
- 2026-12-22 architect (unblock-T558a, ADR-0067): depends += T588, T589, T590, T591, T592, T593, T594, T595, T596, T597, T598, T599 (E14.6)
- 2026-12-23 architect (arch-followups-1223): depends += T558d, T558e, T559b, T599a, T599b
- 2026-12-23 orchestrator: depends += T558g, T596a (follow-ups of T558b, T596)
- 2026-12-24 architect (unblock-T558a cycle 2): depends += T558i, T558j, T558k, T599c
