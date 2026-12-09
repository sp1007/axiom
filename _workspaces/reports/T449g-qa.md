# T449g QA gate

## Round 0

Scope: tooling-only (`tools/taskgate.py`, `tools/tests/taskgate/test_taskgate.py`). Snapshot `build-snap-T449g` (HEAD f97be21 + the task's files). No compiler build was needed for the unit work. The end-to-end run used the existing main-tree compiler `build/axiomc2.exe`.

### Change set
`taskctl.py changes T449g` stages only `_workspaces/reports/T449g-report.md`, `tools/taskgate.py` and `tools/tests/taskgate/test_taskgate.py`, with no REFUSED line. The snapshot also shows `tests/selfhost/generated-files.txt` modified. That file is dirty in the main tree and belongs to another task; it is not in this task's change set and is not staged.

### Checks and evidence
1. Taskgate self-tests (`python tools/tests/taskgate/run_selftests.py`, in the snapshot): `SELFTEST 50 tests, 0 failures, 0 errors`.
2. `python tools/axtest.py --filter tools -j 2`: `TOTAL 21 PASS 21 FAIL 0 SKIP 0 XFAIL 0`, WEAK-NATIVE 0. The acceptance criterion `python tools/axtest.py tools` is read as a `--filter` run, as the implementer did, because the runner takes no positional argument.
3. `python tools/archcheck.py`: `270 files scanned, 0 violations` (also after adding my test).
4. Acceptance criteria:
   - Two-part SKIP, sorted lists and reasons: `test_skipped_records_two_parts_sorted_dedup_counts_unchanged` and `test_gate_json_and_markdown_list_skipped_ids` pass. The id present in both parts counts once in the total, and the output does not depend on input order.
   - Counts unchanged: the SKIP count is still 4 in the end-to-end self-test. The real JSON has the same `ids/results/PASS/FAIL/SKIP/XFAIL/CACHED` keys in `parts.*` and `total`, with the correct values. The only new key is `skipped` in each part and in `total`. The top-level key set is unchanged.
   - No SKIPs: `test_gate_without_skips_has_empty_skipped_lists` gives empty lists, SKIP 0 and no "Skipped" section.
   - Markdown "Skipped" section: grouped by reason, truncated at 50 with "... N more skipped" (covered by a 60-entry unit test).
5. Older consumers: nothing in the repo reads `parts` or `total` from the taskgate JSON besides `taskgate.py` itself and its tests. A grep of `.claude/`, `tools/` and `tests/tools/` found only `axiom-qa.md` references. The change is purely additive, so fullrun.py and the autopilot are unaffected.
6. Real end-to-end taskgate run, in the snapshot:
   `python tools/taskgate.py --task T449g --changed @changed.txt --compiler "<main>/build/axiomc2.exe" --build-dir "<main>/build" --exclude-requires axiom0-internal -j 2 --extra ui/numeric/float_bootstrap.ax ui/comptime/static_err.ax --json-out _workspaces/artifacts/taskgate-T449g.json`
   - `changed.txt` holds a single non-test path, `_workspaces/reports/T449g-report.md`. I narrowed the change set on purpose. The default change set includes `tools/taskgate.py`, and that derived a 150-id affected set that was mostly `tests/selfhost/**` and would have run for hours on the shared machine. I started that default run, then killed it after about 30 minutes. It exited 1 because I killed it, not because of a test result.
   - Result: exit 0, `TOTAL 58 PASS 56 FAIL 0 SKIP 2 XFAIL 0`, archcheck clean, `BASELINE OK`, 0 failing ids, smoke of 35 ids over 33 groups.
   - The JSON has `parts.own.skipped` and `total.skipped`, each listing the same two ids (`ui/comptime/static_err.ax` and `ui/numeric/float_bootstrap.ax`) with reason `requires axiom0-internal (excluded for this compiler)`. `parts.affected.skipped` and `parts.smoke.skipped` are `[]`.
   - The markdown shows `Skipped (2):` followed by `- requires axiom0-internal (excluded for this compiler): ...`.
7. Mutation check (in a copy of `tools/` in the scratchpad, not in the snapshot): I changed `r.get("state") == "SKIP"` to `"SKIPX"` in `skipped_records`. Result: `test_skipped_records_two_parts_sorted_dedup_counts_unchanged` and `test_gate_json_and_markdown_list_skipped_ids` both FAIL (`Ran 2 tests ... FAILED (failures=2)`). The skip collection is proven covered.
8. Spec, scope and shared-file checks: no compiler or bootstrap files changed. The two shared files (`tools/taskgate.py`, `tools/tests/taskgate`) are the task's own `paths:`. No diagnostics, no native-run tests and no `docs/` edits. The native-evidence step does not apply, because no run or diff tests were added or touched.
9. Adversarial test added: `test_skipped_records_edge_cases_qa`. It covers results with missing `mode` or `message` keys (normalised to `""`), duplicate records collapsing, XFAIL and FAIL not counted as skips, ids with no results, and empty input. It passes in the snapshot.

### Findings
None blocking. Notes only:
- N1: a test without modes (ui/ui-like) prints as `` `id` [] `` in the markdown, because its `mode` is empty (seen in the real run). This is cosmetic. Suggest omitting empty brackets in a later tidy-up.
- N2: the tool self-test part (`tools:` entries) did not appear in the real run, because I narrowed the change set. The self-tests were run directly (item 1).

### Files changed
- tools/tests/taskgate/test_taskgate.py

VERDICT: PASS round=0
