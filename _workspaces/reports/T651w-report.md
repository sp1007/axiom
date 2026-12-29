# T651w — Classify remaining Linux ids (impl round 0)

## Summary
Classified the remaining selfhost `@link("kernel32")` bundle native legs and the
windows-named std tests from the T313 Tier-2 sweep, mode-scoped, and removed the
stale `build_scaling_o1` baseline line. No baseline additions, no cap weakening.

## Changes
- `tests/windows-only.list`: +61 lines.
  - 28 selfhost bundles × [native]/[native-O1] (abi×2, ast, cap, kernel×4,
    kernel_source_diag, lex×2, lexer, obj, obj_link_driver_diff, opt_unit, own_init,
    parse×2, parser×2, resolve, resolve_hir, source×2, traits, typeck, verify×2):
    "bundle links kernel32 (@link), which x86_64-linux does not support yet (T659);
    the interp leg still runs" — same pattern as T651u.
  - 5 windows std tests whole-test (fs_links_windows, qa_paths_windows,
    host_services_windows, console_write_windows, long_paths_windows): oracle
    compiles/runs the x86_64-windows variant on the host; a Linux host cannot run
    the PE; proposed Linux-variant follow-up named per line.
- `_workspaces/baseline-failures.txt`: removed
  `perf/build_scaling/build_scaling_o1.test` (T313 sweep: BASELINE NOW PASSING).

## Evidence (snapshot build-snap-T651w, compiler build-snap-T313 axiomc3_O1)
- Before: affected selfhost dirs `--no-cache -j 2`: TOTAL 122 PASS 58 FAIL 60
  SKIP 4 — 56 fails are the 28 bundles × 2 native legs, all
  `AX_TARGET_UNSUPPORTED_OP: x86_64-linux does not support @link`; the other 4
  are obj_link_driver e2e/cli_edges/smoke/bounds (separate class, T442b).
- After: named ids `--no-cache -j 2`: TOTAL 117 PASS 55 FAIL 0 SKIP 62,
  exit 0, WEAK-NATIVE 0. Interp legs still run and pass.
- Mutation: removing the two qa_ast_all lines in the snapshot brings back
  FAIL 2 (interp still PASS); list restored byte-identical.
- Smoke: TOTAL 60 PASS 55 FAIL 0 SKIP 5. archcheck: 511 files, 0 violations.
- harness_check: 4 problems, all pre-existing task-format notes (T651w/T651x
  "no Acceptance section" from the architect's short task files), not from
  this change.

## Out of scope (unchanged, other tasks)
std/num AX_IO_WRITE_FAILED, bootstrap/obj-link ids, panic_hook_slot,
tls_clobber opcode_semantics — T651x/T442b classes from T313 round 1.

## Files changed
- tests/windows-only.list
- _workspaces/baseline-failures.txt

STATUS: COMPLETE round=0
