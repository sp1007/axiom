# T468a QA gate — round 0

Task: remove stale `// native-after: T472` markers from `tests/conformance/p12/e12_3_simd_vectors`.
Snapshot: `build-snap-T468a` (HEAD cb61f77 + the task's changes; compiler `build/axiomc2.exe`).

## Findings
No blocking finding. PASS.

## 1. Change set (git diff against HEAD)
- `git diff HEAD --stat -- tests/conformance/p12/e12_3_simd_vectors`: 9 files, 9 deletions, 0 insertions.
- The unique changed line is `-// native-after: T472`, 9 times (one per file). No other content changed.
- The only other snapshot difference is the harness-regenerated `tests/selfhost/generated-files.txt`
  (not part of the task's own change). No compiler/std source is touched.

## 2. Acceptance criteria
- [x] `grep -rn "native-after" tests/conformance/p12/e12_3_simd_vectors` finds nothing (rc=1).
- [x] `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --std-root <abs>/std --exclude-requires axiom0-internal --no-cache -j 2 -v conformance/p12/e12_3_simd_vectors`
  gives `TOTAL 27 PASS 27 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0` (9 tests x interp / native / native-O1),
  and 0 UNCACHEABLE-skips of native legs.
- [x] Report `_workspaces/reports/T468a-report.md` exists with an exact `## Files changed` list that matches the diff.

## 3. Native evidence and mutation
- Observable results: 6 tests assert exact `stdout:` plus `exit: 0`; the 3 `panic_lane_*` tests assert `exit: 101`.
  So each native leg compares stdout and exit code; none depends on `assert()` alone.
- Own mutation (outside the repo, scratch root): copied `widths_and_types.ax` as `ctl.ax` (unchanged) and `mut.ax`
  (only `// stdout: widths and types ok\n` -> `// stdout: MUTATED\n`).
  Result: `ctl.ax` PASS on interp, native and native-O1; `mut.ax` FAIL on all three legs with
  "stdout differs at byte 0 (expected 8 bytes, got 20 bytes)". The native legs do observe and compare real output.

## 4. Smoke set and archcheck (proportionate; test-only change)
- `python tools/taskgate.py --task T468a ...` was started first. It ran from 13:50 to 15:20 (about 90 min,
  machine shared with other gates) with no output (buffered). Per the orchestrator decision it was stopped at the
  15:20 deadline: only the process tree that I started (root PID 720 and its children) was killed. Its result is not
  used as evidence.
- `python tools/archcheck.py`: `260 files scanned, 0 violations`.
- `python tools/axtest.py ... --smoke --seed 468 --baseline _workspaces/baseline-failures.txt`
  (33 groups + 3 always-included: run/str/hello.ax (Xin chao), ui/typeck/type_unknown.ax (compile-fail),
  diff/002-arithmetic.ax (native-vs-interp)): `TOTAL 55 PASS 55 FAIL 0 SKIP 0`, `BASELINE OK`.
- The smoke run printed `WEAK-NATIVE 3` for `fuzz/qa_seed_test.ax` [native, native-O1] and `opt/qa_dce_run.ax` [native].
  These tests are not in the task's paths or change set (the change touches only `tests/conformance/p12/e12_3_simd_vectors`),
  so they are pre-existing and not caused by T468a; see Follow-ups. The task's own tests have WEAK-NATIVE 0.
- Not run: the taskgate-derived affected set and the full suite (no compiler/std source was changed, so the affected set
  is only the task's own directory, covered in section 2).

## 5. Follow-ups
- Two unrelated tests (`fuzz/qa_seed_test.ax`, `opt/qa_dce_run.ax`) are reported WEAK-NATIVE (exit-0 only, no observable
  expectation). Suggest a small QA task to add `stdout:`/`exit:` expectations. Not a T468a defect.
- `tools/taskgate.py` produced no output for 90 min under load; consider flushing progress lines so a gate can be monitored.

## Files changed
- _workspaces/reports/T468a-qa.md

VERDICT: PASS round=0
