# T563c QA round 0

Gate in snapshot `build-snap-T563c` (Linux, `-j 2`):

- taskgate exit 0: TOTAL 506 PASS 414 FAIL 0 SKIP 92, BASELINE OK,
  WEAK-NATIVE 0 in the task's own/changed tests (30 in the wider run);
  memgate PASS (5 workloads); archcheck clean (534 files, 0 violations);
  smoke-check OK.
- Targeted `ui/generators run/generators run/closure_refill/unwind_gen
  --no-cache`: TOTAL 73 PASS 69 FAIL 0 SKIP 4 (windows-only), WEAK-NATIVE 0.
- p15 conformance: TOTAL 194 PASS 178 FAIL 0 SKIP 16, WEAK-NATIVE 0.
- Smoke: TOTAL 58 PASS 53 FAIL 0 SKIP 5 (windows-only), WEAK-NATIVE 0.
- `axiom0_parse_check`: OK (axiom0 reads the Windows compiler bundle).
- Harness: 3 problems, all pre-existing (T559y/T559z no Acceptance section,
  core.hooksPath `/dev/null` in this VM).
- `taskctl changes T563c` exit 1 only because `compiler/own/unsafe.ax` and
  `tests/run/closure_refill/unwind_gen.ax` lie inside the paths of running
  tasks T558z/T599g, and other tasks' WIP sits under this task's paths
  (`compiler/own/init.ax`, sibling unwind tests, xclos oracle). Accept needs
  `--allow-unlisted` so that WIP is not swept into this task's commit, as the
  impl report states.

Review programs (`_workspaces/reports/T563c/`) checked independently with the
snapshot compiler: count/dcount/dbig/dmut/dflag are refused with
`AX_GEN_SELF_BORROW_ACROSS_YIELD`; dro (read-only Copy capture) runs
`11 11 11 end`. The former flaky run test `unwind_gen.ax` is now a UI refusal
test with the same program, not removed from any list.

Adversarial probing (own programs, snapshot compiler):

- Closure created before `yield`, first called only after it: refused
  `AX_GEN_SELF_BORROW_ACROSS_YIELD`.
- Read-only capture of a non-Copy struct local across `yield`: refused.
- Reassigning a borrow closure into a pre-declared `Option`, struct field or
  array element holding a different closure: refused earlier by type identity
  (`AX_TYPE_MISMATCH`), so no provenance hole there.
- Borrow/refill closure recreated each loop iteration, `next` called from two
  stack depths and the generator moved between calls: runs correctly,
  `d1 2 d2 3 d3 4 d4 none end` (drops exactly once, in order).

Mutation check: changing the expected stdout of
`gen_closure_copy_capture.ax` (`22` -> `23`) in the snapshot made the test
FAIL 3/3; restoring byte-identical made it PASS 3/3 again.

Not verified: Windows leg and `axiom0 build` on the bundle (CI decides);
native `-O0`/`-O1 --panic unwind` (windows-only; SKIP is not PASS). CI was
not rerun, per instructions.

VERDICT: PASS round=0
