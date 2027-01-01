# T558x QA round 0

Gate in snapshot `build-snap-T558x` (Linux, `-j 2`):

- taskgate exit 0: axtest TOTAL 1292 PASS 1142 FAIL 0 SKIP 150; memgate
  PASS 5 workloads.
- Targeted `closure_refill closure_capture --no-cache`: TOTAL 479 PASS 413
  FAIL 0 SKIP 66 (windows-only native unwind legs; skip is not PASS).
- `conformance/p15`: TOTAL 194 PASS 178 FAIL 0 SKIP 16.
- Smoke: TOTAL 61 PASS 56 FAIL 0 SKIP 5.
- archcheck 528 files, 0 violations; `axiom0_parse_check` OK.
- harness: 9 problems, all pre-existing/other tasks (T564y/T564z/T559y/z
  front-matter, hooksPath). `taskctl changes T558x` refused only because
  running T564y shares `compiler/mir/drop.ax` + `compiler/own/unsafe.ax`.

Review probes `_workspaces/reports/T558x/` via interpreter, all exit 101:
heap `| d5 d5 d5`, nested2 `d1 d30 | d2 d50 d31`, two_second
`d1 d20 | d2 d21 d3`, two_second_first `d1 d20 | d2 d21`, two_vars
`d1 d20 | d2 d21 d3` — no double drop, no leak.

Adversarial (own probes): nested closure refilling two members
`d1 d20 | d2 d21 d3` exit 101; three `Vec<R>` members, panic in middle
refill on second call: `| d5 d5 d5 d5` exit 101 (a=2, b dropped by panic,
c=1 — exact, no double free). Three-member matrix tests in suite pass.

Mutation: expected stdout `d2 d21 d3` -> `d2 d21 d21` gives FAIL 1;
restored byte-identical, PASS again.

Not verified: Windows native unwind legs (CI decides), `axiom0 build`
on bundle (accept gate).

VERDICT: PASS round=0
