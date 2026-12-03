# T548a QA

## Round 0

Gate run only inside `build-snap-T548a/` (HEAD + change set). Snapshot axiomc2 present (`build/axiomc2.exe`).

### Checks and evidence
1. `taskctl.py changes T548a`: no REFUSED line. It would stage `_workspaces/reports/T548a-report.md`,
   `tests/selfhost/stage1/stage1_oracle.py` and `tools/axtest.py` (the lock-only file IS staged by accept).
   One "ignored line" notice for the report's `STATUS:` line is normal.
2. Snapshot copy check: `cmp tools/axtest.py build-snap-T548a/tools/axtest.py` and the same for `stage1_oracle.py`
   -> identical to the main-tree files. `git diff HEAD` shows only the intended edits:
   - `tools/axtest.py`: 2 lines in `Runner.program_env` (`env['AXTEST_TIMEOUT_SCALE'] = repr(float(self.timeout_scale))`
     plus a comment). Every other axtest behaviour is untouched. The variable does not start with `AXIOM`/`AX_`, so it is
     not in the cache-key env (`timeout_scale` is already in the key `options`); no cache-key change.
   - `stage1_oracle.py`: `timeout_scale()`, `StepTimeout`, `set_step()`, scaled `run_cmd`, `--timeout-scale` passed to the
     step-4 inner axtest slices, `guarded_main()`. The two fixed `timeout=` call sites (bootstrap 600, step-4 slices 300) and
     the default 180 all go through `run_cmd`, so all are scaled.
3. (1) Tool self-tests: `python -m unittest discover -s tools/tests/axtest` -> `Ran 145 tests ... OK`.
   Live export proof: a throw-away probe `cmd:` test (snapshot only, deleted afterwards) with
   `stdout-contains: SCALE=6.0`: PASS under `--timeout-scale 6`, FAIL under the default (`got SCALE=1.0`) -> the variable
   is exported and tracks the option.
4. (2) Oracle scaling and message: `AXTEST_TIMEOUT_SCALE=0.001 python tests/selfhost/stage1/stage1_oracle.py build/axiomc2.exe <tmp> .`
   -> rc 1, stdout is exactly one line `STAGE1 step1 timed out after 0.6 s (scale 0.001)` (also on stderr), no traceback.
   Step-4 path: with the module imported, `set_step('step4')` + `run_cmd([python, sleep 5], timeout=300)` under scale 0.001
   -> `STAGE1 step4 timed out after 0.3 s (scale 0.001)`. Invalid (`abc`) or non-positive (`-3`) values fall back to 1.0.
5. (3) Genuine hang still fails: the timeout is only multiplied, never removed; the 0.001-scale runs above reproduce the
   failure (exit 1) instead of hanging.
6. (4) `python tools/axtest.py --compiler build/axiomc2.exe --no-cache -j 2 selfhost/stage1/stage1_bootstrap`
   -> `TOTAL 1 PASS 1 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`.
   With `--timeout-scale 6`, while a second `-j 2 --no-cache run/drop ui/parse` run executed concurrently:
   stage1_bootstrap `TOTAL 1 PASS 1 FAIL 0`; the concurrent run `TOTAL 248 PASS 248 FAIL 0`.
7. (5) `python tools/archcheck.py` -> `252 files scanned, 0 violations`.
8. Native-evidence rule (4a): the task adds/changes no `.ax` run test; the stage1 test checks `exit: 0` plus
   `stdout-contains: STAGE1-PARITY OK` (and the oracle compares interp/native outputs itself). Satisfied.
9. Scope notes: the change is test tooling only (no `bootstrap/axiom0`, no spec change, no diagnostics). `taskgate.py`
   smoke set was not run: the only runner change is one added child-env variable outside the cache key, covered by the 145
   axtest self-tests, the live probe, and a 248-test `run/drop ui/parse` run under the modified axtest.
   `reqcov` unaffected (covers REQ-TST-089 only).

### Findings
None.

### Harness note (not a task finding)
`taskctl snapshot` skips a file the task holds only under `locks:` (here `tools/axtest.py`), so the orchestrator must copy
it by hand for gating, whereas `taskctl changes` / accept do stage it. Suggest the architect decide whether snapshot should
also copy lock-only files that appear in the task's report `## Files changed`.

### Follow-ups
- `tests/README.md` does not document `AXTEST_TIMEOUT_SCALE`; add one line when that file is next touched.

### Files changed (QA)
- (none; probe test was created and deleted in the snapshot only)

VERDICT: PASS round=0
