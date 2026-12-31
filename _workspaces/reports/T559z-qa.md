# T559z — QA round 0

Gate in snapshot `build-snap-T559z` (branch `muse`, Linux, python3, `-j 2`):

- taskgate (`--task T559z`, changed = `compiler/diag/emitter.ax` +
  guard test): exit 0 — axtest TOTAL 211 PASS 203 FAIL 0 SKIP 8,
  BASELINE OK, WEAK-NATIVE 0 in the task's own tests, archcheck
  519 files 0 violations, smoke-check OK, memgate PASS (5 workloads).
- Targeted: the 4 CI-failing ids (`ui/derive/cycle_err`,
  `cycle_long_err`, `cycle_tuple_err`, `qa_cycle_array_err`) plus the
  new guard `ui/compiler_ends/derive_cycle_not_doubled_err`:
  TOTAL 5 PASS 5 FAIL 0, WEAK-NATIVE 0.
- Smoke: TOTAL 57 PASS 52 FAIL 0 SKIP 5 (windows-only, not PASS).
- archcheck standalone: 519 files, 0 violations.
- `tools/axiom0_parse_check.py --root build-snap-T559z`: OK.
- `taskctl changes T559z`: exit 0, exactly the 2 files + report.
- `harness_check`: 2 problems, neither from this change set —
  `core.hooksPath=/dev/null` (VM environment) and the ci_fix task
  file has no Acceptance section (arch-created).

Adversarial probing with the snapshot compiler:

- Deriving cyclic struct with a long field name
  (`a_very_long_field_name_here: Deriving`): only `AX_DERIVE_CYCLE`,
  no duplicate `AX_TYPE_CYCLE` — the dedup is not defeated by the
  16-byte label window.
- Two deriving cycles plus a separate plain cycle in one file:
  2× `AX_DERIVE_CYCLE` + 1× `AX_TYPE_CYCLE`, 3 errors — plain
  infinite-size types still report, each derive cycle reported once.

Mutation: guard expectation `AX_DERIVE_CYCLE` → `AX_TYPE_CYCLE` made
the guard FAIL (TOTAL 1 FAIL 1); restored byte-identical (`cmp`
clean) and green again (PASS 1).

Not verified: Windows leg and the full hosted subset re-run (the
4 failing ids are green and platform-independent diagnostic
handling; CI decides). No tests dropped, no expectations weakened,
no CI list changed.

VERDICT: PASS round=0
