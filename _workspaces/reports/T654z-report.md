# T654z report

CI red at T654 (2ae0659d) hosted subset both platforms: reproduced locally.
Failing test: `run/target_desc/target_desc.test`. Its oracle assembles a
probe bundle in a temp directory and ran the compiler there without
`--std-root`, so `use std.sync.atomic.Atomic` (from the prelude) failed with
AX_NAME_UNRESOLVED_IMPORT. Locally the test only passed when cwd happened to
contain `std/`. Fix: pass `--std-root <root>/std` to both the `--interp` run
and the `-O0`/`-O1` builds, same pattern as other oracles
(build_graph, panic_hook_slot). No test weakened; expected stdout unchanged.

Verification (snapshot build-snap-T654z, seed-A compiler, -j2):
- before fix: target_desc TOTAL 4 PASS 3 FAIL 1 (AX_NAME_UNRESOLVED_IMPORT)
- after fix: target_desc TOTAL 4 PASS 4 FAIL 0, WEAK-NATIVE 0
- smoke: TOTAL 61 PASS 56 FAIL 0 SKIP 5 windows-only
- archcheck: 514 files, 0 violations
- axiom0_parse_check: OK
- ci_hosted --check (linux list): OK

Not verified locally: full hosted subset and Windows leg (RAM; stage-3 build
timed out waiting for memory) — CI after push decides. No old tests edited,
no windows-only/baseline/golden changes.

## Files changed
- tests/run/target_desc/target_desc_oracle.py
- _workspaces/reports/T654z-report.md
- _workspaces/tasks/doing/T654z-e16-1-ci-red-hosted-subset.md

STATUS: COMPLETE round=0
