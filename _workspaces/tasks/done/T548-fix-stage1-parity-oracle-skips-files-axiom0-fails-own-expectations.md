---
id: T548
title: Baseline fix — selfhost/stage1/stage1_bootstrap.test compares axiom0 and axiomc on tests/ui/resolve/ui_tests.ax, whose expectations the frozen axiom0 no longer meets since T428m
phase: P13-low-level-systems-unsafe-frees
owner: axiom-qa
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: []
priority: 15
status: done
attempts: 1
timeout_min: 300
paths: [tests/selfhost/stage1/stage1_oracle.py]
locks: [tests/selfhost/stage1/qa_stage1_oracle_diff_diag.py, tests/selfhost/stage1/qa_t547_post_freeze_edges.py, _workspaces/baseline-failures.txt]
spec: [spec/SPEC-20-selfhost.md, spec/decisions/ADR-0041-complete-suite-baseline-and-test-cache.md]
covers: [REQ-TST-089]
started: 2026-11-30 17:48:25
finished: 2026-11-30 19:01:20
---
# T548 — The stage-1 parity oracle compares only files the frozen axiom0 gets right

## Why
`_workspaces/reports/T428l-qa.md` Follow-up 1, triaged in `_workspaces/reports/triage-2026-11-30-followups.md`.
`stage1_oracle.py` step `step2:check-json` requires byte-identical canonical `check --json` from `axiom0` and `axiomc1`
on the first 3 non-helper files of each `UI_DIAG_PATTERNS` glob. T428m (31b7dd49) made axiomc bind paths inside generic
arguments and added a second expected `AX_NAME_UNRESOLVED` on line 3 of `tests/ui/resolve/ui_tests.ax`
(`let x: Unknown<T> = 0;` plus `//~^`). axiom0 is frozen (after T087) and reports only the first one: 5 diagnostics vs
6 on a clean HEAD b724186a. axiomc is right (the UI test passes with axiomc); axiom0 is frozen-correct for its subset.
This is the same class as T547 (post-freeze divergence), but axiom0 emits no `AX_TYPE_UNSUPPORTED_IN_BOOTSTRAP` here, so
T547's filter does not see it.

## Scope
1. In step 2, a sampled UI file belongs to the frozen subset only if **axiom0's own diagnostics satisfy the file's
   `//~` annotations** (use the same annotation parser/matcher `tools/axtest.py` uses for `test: ui` files — import it,
   do not write a second parser). A file axiom0 fails is skipped exactly like T547's post-freeze files and the next
   matching file of the pattern is taken. Keep T547's `AX_TYPE_UNSUPPORTED_IN_BOOTSTRAP` rule. No file-name lists.
2. Print `STAGE1-PARITY skipped-post-freeze: <rel> (axiom0 fails its own expectations)`; `STAGE1-PARITY OK` unchanged.
   The starvation guard of T547 (a pattern with ≥ 1 candidate ending with 0 compared files fails) stays.
3. Unit cases in `qa_stage1_oracle_diff_diag.py` (or `qa_t547_post_freeze_edges.py`): a fake axiom0 output that misses
   one `//~` expectation is skipped; a file where axiom0 meets its expectations but axiomc differs still FAILS.
4. Run `stage1_bootstrap.test` to the end. A later-step failure not caused by the oracle is reported with evidence
   (`STATUS: BLOCKED`), not patched here.
5. Remove this task's line from `_workspaces/baseline-failures.txt`.

## Acceptance
- [ ] `selfhost/stage1/stage1_bootstrap.test`, `qa_stage1_oracle_diff_diag.test` and `qa_t547_post_freeze_edges.test`
      pass; the log shows `skipped-post-freeze: tests/ui/resolve/ui_tests.ax` and still 3 compared `tests/ui/resolve` files.
- [ ] Mutation (scratch copy only): make the axiomc side of a compared (non-skipped) file report one extra or one fewer
      diagnostic → step 2 fails (the new rule never skips on axiomc's behaviour, only on axiom0's).
- [ ] `bootstrap/axiom0`, `tests/ui/resolve/ui_tests.ax` and `compiler/` unchanged.
- [ ] Gate: task tests + `selfhost/stage1` group + smoke; failing ids ⊆ `_workspaces/baseline-failures.txt`.
- [ ] Report `_workspaces/reports/T548-report.md` with an exact `## Files changed`.

## Out of scope
- Any axiom0 change (frozen) or resolver change; splitting `ui_tests.ax` (the generic rule makes future post-freeze
  fixes to sampled UI files safe without touching the tests).

## Notes
- Evidence: `_workspaces/reports/T428l-qa.md` "`selfhost/stage1/stage1_bootstrap.test`: pre-existing at HEAD".
- Rationale for the rule: parity is only meaningful where the frozen compiler is correct; correctness of axiomc on the
  same file stays checked by the UI test itself.

## Log
- 2026-11-30 created by architect (`_workspaces/reports/triage-2026-11-30-followups.md`)
- 2026-11-30 17:48:25 started (attempt 1) T548-impl
- 2026-11-30 19:01:20 accepted by QA -> done
