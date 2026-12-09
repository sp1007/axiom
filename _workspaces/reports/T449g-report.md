# T449g report — taskgate itemises SKIP ids

## Summary
`tools/taskgate.py` now lists every skipped test, not just the SKIP count.

- New helper `skipped_records(by_id, ids)` returns `{"id", "mode", "reason"}` for each SKIP result. The reason is the runner's skip `message`. The list is deduplicated and sorted by (id, mode, reason).
- `part_counts` adds a `skipped` list to each of `parts.own`, `parts.affected` and `parts.smoke`. It adds the same field to `total`, which is the deduplicated list over all ids. `PASS/FAIL/SKIP/XFAIL/CACHED/ids/results` keep their names and values.
- The markdown summary has a "Skipped (n):" section after the part table. It groups ids by reason and stops after 50 entries (`SKIPPED_LINES_MAX`) with a "... N more skipped" line. It prints nothing when there are no SKIPs.
- No change to which tests are skipped or to the gate policy.

## Tests (`tools/tests/taskgate/test_taskgate.py`)
- `test_skipped_records_two_parts_sorted_dedup_counts_unchanged`: fake results with SKIPs in two parts. It checks the sorted lists and reasons, that an id in both parts counts once in the total, that input order doesn't matter, and that markdown grouping and 50-entry truncation work.
- `test_gate_json_and_markdown_list_skipped_ids`: an end-to-end gate run with two `skip-unless: tool` tests. It checks the JSON `skipped` lists, the sort order, that the `SKIP` count is unchanged (4), and the markdown line.
- `test_gate_without_skips_has_empty_skipped_lists`: a run without SKIPs gives empty lists, `SKIP` 0, and no "Skipped" section.

## Evidence
- `python tools/tests/taskgate/run_selftests.py`: `SELFTEST 50 tests, 0 failures, 0 errors`.
- `python tools/axtest.py --filter tools -j 2`: `TOTAL 21 PASS 21 FAIL 0 SKIP 0 XFAIL 0`. I read `python tools/axtest.py tools` as a `--filter` run, because the runner takes no positional argument.
- `python tools/archcheck.py`: `270 files scanned, 0 violations`.

## Files changed
- tools/taskgate.py
- tools/tests/taskgate/test_taskgate.py
- _workspaces/reports/T449g-report.md

STATUS: COMPLETE round=0
