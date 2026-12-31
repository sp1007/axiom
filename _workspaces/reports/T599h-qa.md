# T599h — QA

## Round 0
Gate in snapshot `build-snap-T599h` (branch `muse`, Linux, `-j 2`),
report `STATUS: COMPLETE round=0`.

- `taskctl changes T599h` exit 0: exactly the 20 files in the report,
  all inside `paths:`; no REFUSED.
- Taskgate (`tools/taskgate.py --task T599h --compiler build/axiomc2
  --build-dir build --exclude-requires axiom0-internal -j 2`): exit 0,
  `TOTAL 785 PASS 682 FAIL 0 SKIP 103 XFAIL 0`, BASELINE OK, failing
  ids none, WEAK-NATIVE 0 in the task's own/changed tests (18
  pre-existing elsewhere), cache mismatch none, unmatched none,
  21 selfhost ids deferred to the periodic full run.
- Memgate (inside taskgate): PASS, 5 workloads, milestone M2.
- Smoke (`axtest --smoke --no-cache -j 2`): TOTAL 61 PASS 56 FAIL 0
  SKIP 5 windows-only (not PASS).
- Archcheck: 519 files, 0 violations. `axiom0_parse_check --root .`:
  AXIOM0-PARSE OK. Harness: only the 3 pre-existing problems
  (T559y/T559z no Acceptance, hooksPath environment), none in this
  change set.
- Targeted `--no-cache`: `or_pattern_bind` + `line_separated`
  TOTAL 15 PASS 15 FAIL 0 (run basic/wide interp+native+native-O1
  with exact stdout/drop counts; ui missing/extra/other-type/
  duplicate/non-exhaustive; parse golden struct/enum/literal/
  pattern/use).

Adversarial probes (own programs, snapshot compiler, interp and
native agree):
- Swapped binding positions across three alternatives
  (`E.A(x, r) | E.B(r, x) | E.C(x, r)`), or-pattern nested in a
  struct pattern over a line-separated struct literal, and a failing
  guard that rebinds in the next arm: exact output
  `d2 n1=12 / d7 n2=112 / d3 n3=4 / end` — each moved payload drops
  exactly once, no double drop on guard failure.
- Negative: `mut` mismatch between alternatives and a name missing
  in a nested or-pattern both give `AX_NAME_OR_PATTERN_MISMATCH`,
  exit 1. Same-line fields without a separator, in a struct
  declaration and in a struct literal, are still parse errors
  (line break is the separator, not whitespace).

Mutation (native evidence): expected stdout `n1=1` -> `n1=9` in
`tests/run/or_pattern_bind/basic.ax` (snapshot only) FAILs all
3 modes (interp/native/native-O1); restored byte-identical
(sha256 `ffa53cb4...` before and after), green again 3/3.

Not verified locally: Windows leg, STAGE0-GUARD, formatter canonical
output for the new spellings (no fmt CLI; fmt targeted tests are in
the taskgate affected set and pass). No AST/HIR/MIR shape change, so
`tests/conformance/p15` not required. No old test, golden, baseline
or threshold changed.

## Files changed
- _workspaces/reports/T599h-qa.md

VERDICT: PASS round=0
