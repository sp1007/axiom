# T564y QA round 0 (ci_fix)

Gate in snapshot `build-snap-T564y` (Linux, -j2). Note: snapshot also
carries uncommitted T558x WIP in compiler/mir/drop.ax and
compiler/own/unsafe.ax (shared tree); the T564y diff itself is only the
`*mut HirStmt` annotations + HirStmt import, verified against HEAD.
Compiler used: build-snap-T558x/build/axiomc2 (snapshot has no own
build; stage-3 build attempt did not finish under parallel load).

- taskgate: exit 0 — TOTAL 1123 PASS 1027 FAIL 0 SKIP 96, memgate PASS
  5 workloads (inside taskgate and standalone).
- Targeted closure_refill --no-cache: TOTAL 45 PASS 17 FAIL 0 SKIP 28
  (windows-only, not PASS), WEAK-NATIVE 0.
- Smoke: TOTAL 61 PASS 56 FAIL 0 SKIP 5 (windows-only).
- archcheck: 530 files, 0 violations.
- axiom0_parse_check: AXIOM0-PARSE OK.
- Mutation: expected stdout d2 3 -> d2 9 in unwind_no_panic gave FAIL;
  restored byte-identical, PASS again.
- Reviewer verified axiom0 build on bundle rc 0 with this fix; impl
  reproduced ICE before / rc 0 after locally.

Not verified: Windows leg (CI decides) stage-2/3 + fixed point.
Accept must not sweep T558x WIP in the two files.

VERDICT: PASS round=0
