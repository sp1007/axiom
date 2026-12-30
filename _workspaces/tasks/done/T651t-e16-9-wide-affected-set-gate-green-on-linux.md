---
id: T651t
title: E16.9 — The wide compiler affected set is green on Linux (16 pre-existing gate failures from T799o)
phase: P16-targets-platforms
owner: axiom-qa
reviewer: axiom-architect
model: sonnet
gate_model: opus
depends: [T651s]
priority: 5
status: done
attempts: 1
paths: [tools/taskgate.py, tools/axtest.py, tools/tests/taskgate, tools/tests/axtest, tests/windows-only.list, _workspaces/baseline-failures.txt]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md, spec/decisions/ADR-0068-linux-host-first.md]
covers: [REQ-OWNER-015]
timeout_min: 300
started: 2026-12-29 00:00:41
finished: 2026-12-29 00:29:58
---
# T651t — E16.9 — The wide compiler affected set is green on Linux

## Goal
T651r and T651s greened the backend and interp affected sets on Linux. T799o's wide affected
set found the next layer: 16 ids failing outside the baseline, all pre-existing on Linux
(identical legs with the pre-change compiler). Until fixed, every gate reaching these compiler
modules is red on Linux.

## Evidence (2026-12-29, T799o QA round 1, _workspaces/reports/T799o-qa.md)
Gate planned 1137 ids, memgate PASS, archcheck clean, axtest 2141/1713/28 fail legs/400 skip.
The 16 ids: 12 selfhost bundles whose native/native-O1 legs contain `@link("kernel32")`,
rejected on x86_64-linux (`backend/qa_backend_native`, `drop/qa_drop_all`, `hir/qa_hir_all`,
`interp_opt/qa_interp_opt_native`, `lir/qa_lir_from_ax`, `lir/qa_lir_from_mir_and_seam`,
`mir/qa_mir_builder_and_drop`, `mir/qa_mir_text_roundtrip`, `own_mir_verify/qa_own_mir_diff_native`,
`typeck_traits/qa_typeck_traits_all`, `types/qa_types_exhaust`, `types/qa_types_layout`), plus
4 `link/` gnu-ld ids (`dll/gnu_ld_run`, `dll/qa_t431_tls_and_std_reachability_bounds`,
`dll/rt_tls_and_std_reachability`, `gnu_ld_t504/gnu_ld_t504`).

## Scope
Classify each id as in T651r/T651s: (a) windows-only mode pattern with reason and lifting task
(T659 for `@link` bundles), interp legs keep running; (b) cross-targetable; (c) real Linux
defect — fix test/tool side, or file the fix task and admit to baseline with it (ADR-0041).
The gnu-ld ids deserve a hard look: GNU ld exists on Linux, so class (a) needs the actual
reason recorded, not assumed.

## Acceptance
- [ ] A simulated gate with a wide change set (e.g. `compiler/mir/builder.ax` +
      `compiler/types/typeck.ax`) exits 0 on Linux at clean HEAD, or fails only on baseline
      ids each with a fix task.
- [ ] Smoke, archcheck, harness_check, reqcov --strict exit 0; Windows unchanged via CI.
- [ ] Report lists every id with its class; last line `STATUS: COMPLETE round=0`.

## Out of scope
- Implementing `@link`/DT_NEEDED on ELF (T659). Editing `docs/` or `bootstrap/axiom0/`.

## Log
- 2026-12-29 created by architect from the T799o QA follow-ups.
- 2026-12-29 00:00:41 started (attempt 1) T651t-impl
- 2026-12-29 00:29:58 accepted by QA -> done
- 2026-12-30 10:13:17 reconciled: nothing to commit (already in history under another subject)
