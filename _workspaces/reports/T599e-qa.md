# T599e QA — round 0

Gate in snapshot build-snap-T599e (branch muse, Linux, -j2):

- taskgate exit 0: TOTAL 625 PASS 534 FAIL 0 SKIP 91, baseline OK, memgate PASS,
  archcheck 512 files 0 violations, WEAK-NATIVE 0 in task tests.
- Fixed-point O1: axiomc2_O1 == axiomc3_O1 sha256 a2ee759f…
- axiom0_parse_check: AXIOM0-PARSE OK. taskctl changes exit 0.
- Targeted method_lookup: TOTAL 26 PASS 26 FAIL 0 (incl. QA adversarial qa_tiers:
  inherent wins ordinary call, qualified A.go/B.go reach each visible trait).
- Mutation: expected stdout 3142→9999 gave FAIL 3/3 modes; restored byte-identical,
  PASS 3/3.
- Deleted tests checked: ambiguous_call_err said "until T599e"; ambiguous_std_call_err
  (M.default inherent vs Default) now covered by run/method_lookup/inherent_first
  (inherent 999, qualified trait calls) — deletion justified, behavior pinned by run tests.
- harness_check: hooksPath environment problem pre-existing; duplicate-id warning is a
  snapshot worktree artifact (todo at HEAD + doing copy).
- Not verified on Linux: windows-only legs (91 SKIP in gate) — CI Windows decides.
  Accept needs --include-unlisted for QA test qa_tiers.ax.

## Files changed
- tests/run/method_lookup/qa_tiers.ax
- _workspaces/reports/T599e-qa.md

VERDICT: PASS round=0
