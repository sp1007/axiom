---
id: T549
title: Fix — optir_verify_contract reads uninitialised preds[] when pred_count exceeds bb_count (force_verify_fail hooks); typed loads of fresh arena memory left in other opt probe templates
phase: P13-low-level-systems-unsafe-frees
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: []
priority: 40
status: done
attempts: 1
paths: [tests/run/static_items/opt_static_summary_alias_probe.ax.in, tests/run/opt_alias/qa_t545_strict_interp.py, tests/run/opt_bce/opt_bce_probe.ax.in, tests/run/opt_ipa_devirt/opt_ipa_devirt_probe.ax.in, tests/run/opt_lto/opt_lto_probe.ax.in, tests/run/opt_passmgr/passmgr_contract_probe.ax.in, tests/run/opt_pgo_gc/opt_pgo_gc_probe.ax.in, tests/opt/optir_verify_bounds]
locks: [compiler/opt/optir/mod.ax, compiler/opt/escape/mod.ax, compiler/opt/sroa/mod.ax]
spec: [spec/SPEC-50-unsafe-ub-ffi.md]
covers: [REQ-CAP-037, REQ-CAP-038]
started: 2026-11-30 22:25:12
finished: 2026-12-01 02:53:39
---
# T549 — No uninitialised reads in the optimizer verifier or the probe harnesses

## Why
`_workspaces/reports/T545-qa.md` F1/F2. The `force_verify_fail` hooks (`compiler/opt/escape/mod.ax:~7336`,
`compiler/opt/sroa/mod.ax:~3911`) set `(*bb0).pred_count = 999999` to test PassManager rollback;
`optir_verify_contract` (`compiler/opt/optir/mod.ax:~4211`) then indexes `preds[p]` up to that count and reads
uninitialised / out-of-range memory (UB-04 under the strict oracle). The opt_escape probe therefore needs a special case
in `tests/run/opt_alias/qa_t545_strict_interp.py`. Separately, `opt_static_summary_alias_probe.ax.in:228` still loads a
`MemOptStats` from fresh arena memory with a typed load.

## Scope
1. `optir_verify_contract` (and every other consumer in `optir/mod.ax` that iterates `preds`/`succs`) rejects
   `pred_count`/`succ_count` greater than the allocated capacity or `bb_count` **before** indexing, as a verifier
   failure (the same failure path the rollback test expects). Keep the hooks as they are unless the bound check alone is
   not enough.
2. Remove the opt_escape special case from `qa_t545_strict_interp.py`; the opt_escape probe passes the strict oracle.
3. `opt_static_summary_alias_probe.ax.in:228`: replace the typed load with a struct literal (as T545 did elsewhere).
4. Grep the other probe templates in `paths:` for the same pattern (typed load `*(arena_alloc_raw(..) as *const T)`,
   un-zeroed interner maps) and fix each hit.
5. Regression test in `tests/opt/optir_verify_bounds/` (interp + native): a body with an oversized `pred_count` is
   rejected by the verifier without UB.

## Acceptance
- [ ] New test passes (interp, native, native-O1), WEAK-NATIVE 0; under the strict oracle no UB-04 for any of the probes
      in `paths:` and for opt_escape without the special case.
- [ ] `tests/run/opt_*`, `tests/run/static_items`, `tests/opt*`, `tests/selfhost/opt` pass; stage-2 fixed point holds.
- [ ] Report with an exact `## Files changed`.

## Out of scope
- Other verifier checks; changing PassManager rollback semantics.

## Log
- 2026-11-30 created by architect (`_workspaces/reports/triage-2026-11-30-followups.md`)
- 2026-11-30 22:25:12 started (attempt 1) T549-impl
- 2026-12-01 02:53:39 accepted by QA -> done
