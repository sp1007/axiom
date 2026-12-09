---
id: T514i
title: E13.3 diag — `axiomc explain` entry for AX_CAP_DMA_ACTIVE_CONFLICT (code 324), explain registry count 39 → 40 and its three probe pins
phase: P13-low-level-systems-unsafe-frees
owner: axiom-frontend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T514d]
priority: 163
status: todo
attempts: 0
paths: [compiler/diag/explain, tests/run/diag_ux2/diag_ux2_probe.ax.in, tests/run/diag_ux2/qa_t497_probe.ax.in, tests/conformance/p19/e19_4_diagnostics_ai/e19_4_diagnostics_ai_probe.ax.in]
locks: []
spec: [spec/diagnostics.md, spec/SPEC-103-diagnostics-ux-ai-interface.md, spec/SPEC-52-freestanding-runtime-composition.md, spec/decisions/ADR-0058-returned-views-alloc-dispatch-panic-info.md]
covers: [REQ-CAP-140, REQ-CAP-143]
---
# T514i — Explain entry for `AX_CAP_DMA_ACTIVE_CONFLICT`

## Goal
`axiomc explain AX_CAP_DMA_ACTIVE_CONFLICT` (and `--explain 324` / the alias forms the registry supports) prints a
curated explanation: CPU access to a `DmaBuffer<T>` while a `DmaTransfer<T>` owns it, why it is rejected, and the
fix (`transfer.wait_complete()` returns the buffer). T514d added the code (324, name + default message) but no
registry entry, because the count 39 is pinned in three probes outside its `paths:` (T514d QA Follow-up 4).

## Scope
- `compiler/diag/explain/mod.ax`: add the entry in the registry's existing format (area `CAP`, summary, body,
  example with the `//~` erroneous and the corrected program written in canonical syntax: `=` only, `.` paths);
  `EXPLAIN_REGISTRY_COUNT` 39 → 40.
- Raise the three pinned counts 39 → 40:
  `tests/run/diag_ux2/diag_ux2_probe.ax.in:472`, `tests/run/diag_ux2/qa_t497_probe.ax.in:86`,
  `tests/conformance/p19/e19_4_diagnostics_ai/e19_4_diagnostics_ai_probe.ax.in:382`; in `diag_ux2_probe.ax.in` also
  assert that looking up `AX_CAP_DMA_ACTIVE_CONFLICT` returns the new entry.

## Acceptance
- [ ] The three probe tests that previously pinned 39 now pin 40 and pass (interp, native, native-O1 as their
  directives say), including the new lookup assertion for `AX_CAP_DMA_ACTIVE_CONFLICT`.
- [ ] `tests/run/diag_ux2`, `tests/conformance/p19/e19_4_diagnostics_ai`, `tests/run/diag_code_names` and the
  selfhost group `diag` pass.
- [ ] `python tools/build_axiomc.py` reaches `FIXED-POINT (O1) OK`.
- [ ] Report `_workspaces/reports/T514i-report.md` with exact `## Files changed`.

## Out of scope
- Explain entries for other codes; changes to `compiler/diag/code.ax` or to the DMA check itself.

## Notes
- If another `.ax`/`.ax.in` file pins the explain count (grep `EXPLAIN_REGISTRY_COUNT` and `== 39u32` near explain
  code), report it as a blocker with the exact file rather than editing outside `paths:`.

## Log
- 2026-12-09 created by architect (triage of T514d QA follow-ups)
