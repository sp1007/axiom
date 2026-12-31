# T563a QA — E14.3 generator drop flags and panic state

## Round 0

Gate run on Linux (`python3`, `-j2`) in snapshot `build-snap-T563a` (branch `muse`,
HEAD d68272e + change set), refreshed with `taskctl.py snapshot T563a` after adding the
QA adversarial test; bundles regenerated clean (47 generators, 163 files). Report last
line `STATUS: COMPLETE round=0`; `taskctl.py changes T563a` exit 0, exactly the report's
files plus the QA test below.

Evidence:
- Fixed point: sha256(axiomc2) == sha256(axiomc3) == sha256(axiomc2_O1) ==
  sha256(axiomc3_O1) == `80e0170532c0682877216cfe41e1c3d0a086011859c64f9c5762026a618e1dd6`,
  matching the impl report's `FIXED-POINT (O1) OK`.
- Targeted `python3 tools/axtest.py -j2 run/generators mir/generators`:
  TOTAL 52 PASS 48 FAIL 0 SKIP 4, `WEAK-NATIVE 0`. The 4 skips are the windows-only
  native/native-O1 legs of `gen_unwind` and `gen_next_after_panic` (new
  `tests/windows-only.list` entries, `--panic unwind` unsupported on x86_64-linux);
  their interp legs pass. All five review programs (conditional move, yield owned,
  match payload, partial move, unwind) and the four new tests (Box payload, loop
  moved-live-next, array-pattern move, next-after-panic) pass with exact stdout.
- Full taskgate (`tools/taskgate.py --task T563a --compiler build/axiomc2 --build-dir
  build --exclude-requires axiom0-internal -j2`): exit 0; planned 511 ids (own 20,
  affected 474, smoke 33); axtest TOTAL 967 PASS 871 FAIL 0 SKIP 96; BASELINE OK,
  failing ids none; WEAK-NATIVE 0 in the task's own/changed tests; archcheck clean
  (512 files, 0 violations); memgate PASS (corpus small, milestone M2, all 5 workloads
  within caps).
- Smoke `python3 tools/axtest.py --smoke -j2`: TOTAL 57 PASS 52 FAIL 0 SKIP 5,
  `WEAK-NATIVE 0`.
- `python3 tools/axiom0_parse_check.py --root build-snap-T563a`: `AXIOM0-PARSE OK`.
- `harness_check.py`: 1 pre-existing environment problem (`core.hooksPath` forced to
  `/dev/null` in this VM, AGENTS.md rule 9) plus the optional guard-hook warning;
  not introduced by this change, no commit made by QA.

Adversarial (QA-added): `tests/run/generators/qa_nested_cond_partial.ax` — a suspended
inner generator inside a suspended outer one; a struct field conditionally moved before
the inner yield, the other field yielded owned; outer dropped unstarted / after each
resume / completed, on both paths. Exact stdout `0/192/912/192/921/192/921` proves
every value drops exactly once in every state; passes interp/native/native-O1 (3/3).
Mutation spot-proof: expected stdout mutated in the snapshot only (`192` → `193`) gave
FAIL 3/3 modes; restored byte-identical (`cmp` clean) and green again (3/3 PASS).

Not verified on Linux: Windows native/native-O1 legs of `gen_unwind` and
`gen_next_after_panic` (windows-only entries above; read from Windows CI). No skip is
counted as a pass. No existing test, golden, baseline or threshold was changed; the
only list change is the four windows-only entries with reasons.

## Files changed
- tests/run/generators/qa_nested_cond_partial.ax
- _workspaces/reports/T563a-qa.md

VERDICT: PASS round=0
