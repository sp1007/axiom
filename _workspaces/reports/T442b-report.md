# T442b report — Bootstrap/obj-link Linux ids

All five remaining Tier-2 ids are platform-bound, not compiler bugs; each was reproduced
on Linux at HEAD 28bc178f with the self-hosted compiler before classifying:

- `build/stage1_bundle/reduced_compiler.test`: the Linux reduced bundle builds, then the
  reduced compiler hits `stage-1 stub reached #00681`
  (`compiler.own.unsafe_ck.unsafe_get_item_ty`, rc=97) building the full bundle — the stub
  list is recorded over the Windows bundle, whose call graph differs.
- `selfhost/stage1/stage1_bootstrap.test` and `selfhost/fixedpoint/fixedpoint.test`: both
  fail immediately with `bootstrap: error: --stage0 needs axiom0, which only a Windows
  host has; this host builds seed -> A -> B -> C` (rc=2).
- `selfhost/obj_link_driver/axiomc_e2e.test`: `FAIL: axiom0 could not build axiomc (rc=1):
  AX_TARGET_UNSUPPORTED_OP: x86_64-linux does not support @link declarations yet`
  (Windows bundle, PE corpus run on host).
- `selfhost/obj_link_driver/qa_axiomc_cli_edges.test`: same Windows-bundle `@link`
  rejection (`HeapAlloc`/`HeapReAlloc`) when building axiomc for the comparison.

`qa_obj_link_driver_smoke.ax` and `qa_t442_obj_link_driver_bounds.test` already pass
(fixed by T442a).

Change: five mode-honest lines in `tests/windows-only.list`, each with reason and lifting
follow-up (Linux stub list / seed-chain variants; T659 for `@link`). No baseline, no
weakening; the tests still run on Windows CI.

Verification in snapshot `build-snap-T442b`:
- Targeted: TOTAL 7 PASS 2 FAIL 0 SKIP 5 (smoke + bounds pass, five classified skip).
- Mutation: removing the stage1_bootstrap line brings FAIL 1 back; list restored
  byte-identical.
- Smoke: TOTAL 61 PASS 56 FAIL 0 SKIP 5. Archcheck: 511 files, 0 violations.

## Files changed
- tests/windows-only.list
- _workspaces/reports/T442b-report.md

STATUS: COMPLETE round=0
