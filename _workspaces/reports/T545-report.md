# T545 report — latent UB-04 patterns in the opt_* / static_items probe harness templates

## Summary
Removed the two UB-04 patterns T543 left in the probe templates (T543-qa F1/F2). Only the seven `.ax.in` templates in
`paths:` were edited; no bundle, no compiler source, no test manifest. Probe behaviour is unchanged (same stdout).

## Sites changed
- F1 `tests/run/static_items/qa_opt_static_atomic_probe.ax.in` (`probe_init_fe_session`): zeroing loop for `smap_ids`
  after `interner.map_cap = smap_cap`, identical to T543's harness fix.
- F2 (typed loads of fresh arena memory replaced by an initialised value; 34 sites):
  - `tests/run/opt_alias/opt_alias_probe.ax.in` (14): 4x `DiagBuffer` -> `diag_buf_new()`, `DiagSink` -> `diag_sink_new()`,
    9x `MemOptStats` -> new template-local `probe_memopt_stats_new()` (full struct literal). Added `use` of
    `diag_sink_new`, `diag_buf_new`.
  - `tests/run/opt_escape/opt_escape_probe.ax.in` (5): 4x `DiagBuffer` -> `diag_buf_new()`, `DiagSink` -> `diag_sink_new()`.
  - `tests/run/opt_scalar/opt_scalar_probe.ax.in` (1): `DiagSink` -> `diag_sink_new()`.
  - `tests/run/opt_loops/opt_loops_probe.ax.in` (1) and `tests/run/opt_loop_vec/opt_loop_vec_probe.ax.in` (1):
    `MirStmt` -> `mir_stmt_new(MIR_STMT_ASSIGN)` (T543's constructor; the now redundant `mir_stmt_zero` call and import removed).
  - `tests/run/opt_slp_vec/opt_slp_vec_probe.ax.in` (12): `MirStmt` (1) as above; 6x `SlpVecStats`, 2x `LirVecBody`,
    2x `VecLowerStats` -> new template-local `probe_slp_stats_new()`, `probe_lir_vec_body_new()`,
    `probe_vec_lower_stats_new()` (full struct literals); added `use` of `SlpVecRecord`, `LirVecInst`.
  The existing `*_init` / `*_zero` calls that followed each load are kept (harmless, same values).

## Evidence (snapshot build-snap-T545, axiomc2 built with tools/build_axiomc.py)
- Grep of the 7 templates for `*(arena_alloc_raw(`: 0 matches (was 1 + 34 sites incl. the map).
- `axtest --compiler build/axiomc2.exe --no-cache` per group: `run/static_items/qa_opt_static_atomic` 1/1, `run/opt_alias` 13/13,
  `run/opt_escape` 13/13, `run/opt_loops` 19/19, `run/opt_loop_vec` 16/16, `run/opt_scalar` 31/31, `run/opt_slp_vec` 16/16 PASS;
  WEAK-NATIVE 0. (axiom0 alone cannot run opt_slp_vec: its oracle needs axiomc; not related to this change.)
- The oracles build the probes natively, so the UB-04 check was done separately: each assembled probe bundle (oracle's own
  `assemble_*` functions) was run with `axiomc2 run --interp` (UB detector always on):
  - static_atomic, alias, loops, loop_vec, scalar, slp_vec: rc 0, all `PROBE_*=OK`, no `AX_UNSAFE_INTERP_UB`.
  - escape: HEAD template traps at the `DiagSink` typed load (`AX_UNSAFE_INTERP_UB`, UB-04); with this change that trap is gone
    and the run proceeds through `PROBE_ESCAPE_LATTICE_AND_BARRIERS`, `PROBE_INTERPROC_SUMMARIES_AND_SCC`,
    `PROBE_LOOP_AND_DISJOINT_SLOTS`, then hits a different, compiler-owned UB-04 (below).

## Residual finding (outside this task's paths) — follow-up needed
`opt_escape` under `--interp` still reports `AX_UNSAFE_INTERP_UB` in `optir_verify_contract` (`compiler/opt/optir/mod.ax`,
`let pv = (*opt_bbid_at(preds, p)).v`). Cause: `compiler/opt/escape/mod.ax:7336` (and `compiler/opt/sroa/mod.ax:3911`) deliberately
sets `(*bb0).pred_count = 999999` under the `force_verify_fail` rollback test hook; the verifier then iterates `preds[0..999999)`,
reading uninitialised arena memory before it can return false. Not fixable from the templates (the probe's rollback test needs the hook).
Suggested fix for the architect: in `optir_verify_contract` (and any other consumer) reject `pred_count > bb_count` /
`succ_count` beyond the allocated capacity before indexing (a real robustness gain), then re-run the escape probe under `--interp`.
Also not covered by this task: `tests/run/static_items/opt_static_summary_alias_probe.ax.in:228` has one more
`*(arena_alloc_raw(... MemOptStats ...))` typed load (not in `paths:`).

## Notes
- Build: the first two `build_axiomc.py` runs failed in stage 1 with rc=3221225725 (stack overflow in axiom0) after I had
  configured the snapshot build dir by hand with gcc Debug; deleting `build-snap-T545/build` and rerunning gave a clean build.
- The per-task gate (task tests + affected + smoke + archcheck) is left to QA.

## Files changed
- tests/run/static_items/qa_opt_static_atomic_probe.ax.in
- tests/run/opt_alias/opt_alias_probe.ax.in
- tests/run/opt_escape/opt_escape_probe.ax.in
- tests/run/opt_loops/opt_loops_probe.ax.in
- tests/run/opt_loop_vec/opt_loop_vec_probe.ax.in
- tests/run/opt_scalar/opt_scalar_probe.ax.in
- tests/run/opt_slp_vec/opt_slp_vec_probe.ax.in
- _workspaces/reports/T545-report.md

STATUS: COMPLETE round=0
