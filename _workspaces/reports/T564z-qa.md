# T564z QA round 0 (ci_fix)

Snapshot `build-snap-T564z`, Linux, `-j 2`. Change verified annotation-only
in `compiler/interp/interp.ax` (6 pointer bindings annotated; diff vs HEAD
bca1b186 inspected, no semantic change, no test/CI weakening). Snapshot
interp.ax identical to main tree WIP.

Compiler under test: `build-snap-T599k/build/axiomc2` (built 2026-12-31
from HEAD + T599k; snapshot has no build/ of its own, main-tree build is
stale Dec 30 and cannot compile the new iter_gen tests — 26 FAIL with it,
recorded, not a T564z defect). Impl's stage-3 FIXED-POINT and axiom0-shim
check (0 errors, was 1 AX_MOVE_USE_AFTER_MOVE) taken from report; QA did
not rebuild axiom0.

Gate results (QA-run):
- taskgate `--task T564z --changed @file(interp.ax)`: exit 0,
  axtest TOTAL 1177 PASS 807 FAIL 0 SKIP 370, BASELINE OK,
  WEAK-NATIVE 0 in task's own tests, archcheck clean, memgate PASS.
- memgate small: PASS 5 workloads.
- Targeted `iter_gen closure_refill` --no-cache: TOTAL 57 PASS 29
  FAIL 0 SKIP 28 (windows-only, not PASS), WEAK-NATIVE 0.
- Smoke: TOTAL 61 PASS 56 FAIL 0 SKIP 5 (windows-only).
- archcheck: 530 files, 0 violations.
- axiom0_parse_check: AXIOM0-PARSE OK.

Mutation: expected stdout `20 30 40` -> `21 30 40` in
tests/run/iter_gen/adapter_chains.ax gave FAIL 3/3; restored
byte-identical (sha256 ec4a93b7... before/after), PASS 3/3 again.

Not verified: Windows leg (axiom0 -> Stage-1/2/3 + fixed point, hosted
subset) — CI decides; axiom0 check with POSIX shim not re-run by QA.

VERDICT: PASS round=0
