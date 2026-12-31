# T588y report

Fix landed directly on main (CI bootstrap repair), verified by QA on branch
`muse` at f6f1f19f; CI green for 05b0bcf2 per task log.

- `compiler/own/init.ax:3695`: `let n = if (a.proj_count) < b.proj_count { ... }`
  parenthesised so frozen axiom0 does not parse the field access as generic
  arguments; comment records the reason.
- `tests/selfhost/axiom0_field_lt_check.py`: checker no longer lets a later
  `> (` hide a comparison; scans both target bundles.

## Files changed
- _workspaces/tasks/doing/T588y-e14-6-axiom0-field-lt-field-brace.md
- _workspaces/reports/T588y-report.md
- _workspaces/reports/T588y-qa.md

STATUS: COMPLETE round=0
