# T548 report

## Round 0

### Summary
Step 2 of `stage1_oracle.py` now samples a UI file only if axiom0's own diagnostics satisfy that file's `//~`
annotations (in addition to T547's `AX_TYPE_UNSUPPORTED_IN_BOOTSTRAP` rule). `tests/ui/resolve/ui_tests.ax`
(axiom0: 5 diagnostics, annotations expect 6 since T428m) is therefore skipped and the next `tests/ui/resolve` file is
taken.

### Design decisions
- Annotations are read with `axtest.collect_annotations` and the diagnostics document with `axtest.parse_diag_json`,
  both imported from `tools/axtest.py` of the root (`load_axtest`). The matcher loop in `axtest.run_ui` is inline
  (not a callable) and `tools/axtest.py` is outside this task's paths, so `stage0_fails_own_expectations` mirrors its
  rule (severity + code + line, each expectation consumed once, `//~?` any line, exit code 1 iff errors) in ~15 lines;
  there is no second annotation parser.
- Only a definite mismatch skips. A crash, non-JSON output, a malformed annotation or an unreadable file is not
  skipped: it reaches the canonical comparison and fails loudly there (as before T548). The skip function takes no
  axiomc input, so axiomc's behaviour never decides a skip.
- Output: `STAGE1-PARITY skipped-post-freeze: <rel> (axiom0 fails its own expectations)`; T547's line unchanged for the
  bootstrap-unsupported case. The starvation guard is unchanged.
- New helper `frozen_subset_skip_line(rel, result, source, axtest)` holds the decision so it is unit-testable.
- `_workspaces/baseline-failures.txt`: removed the `selfhost/stage1/stage1_bootstrap.test` line and its now-empty
  2026-11-30 comment block.

### Tests
Unit cases added to `qa_t547_post_freeze_edges.py::test_own_expectations_rule`: T428m shape (one expected diagnostic
missing) skipped; extra diagnostic / wrong line / wrong code / wrong severity / exit code inconsistent skipped;
meets-its-expectations not skipped; clean file; `//~?`; crash / junk / malformed annotation / stdout-only; a file where
axiom0 meets its expectations but axiomc has one extra or one fewer diagnostic is compared and the canonical
comparison differs (FAIL); no axiomc parameter in the skip function; oracle source has no own annotation regex.

### Evidence (snapshot build-snap-T548, HEAD b1c7e9c5 + the 3 listed files)
- Build: axiom0 configured with `-DCMAKE_BUILD_TYPE=Release -DCMAKE_C_FLAGS=-Wno-error=stringop-truncation`. The
  plain Release configure fails here with gcc 16.1 (`-Werror=stringop-truncation` in frozen `obj/coff/writer.c`,
  `link/pe/linker.c`); environment issue, not touched by this task (bootstrap/axiom0 is frozen), see Follow-ups.
- `python tools/axtest.py --compiler build/axiom0.exe --no-cache -j 2 --id-file <qa_stage1_oracle_diff_diag + qa_t547_post_freeze_edges>`:
  `TOTAL 2 PASS 2 FAIL 0`.
- `python tests/selfhost/stage1/stage1_oracle.py build/axiom0.exe <tmp> .` (and the same via axtest,
  `selfhost/stage1/stage1_bootstrap.test`: `TOTAL 1 PASS 1 FAIL 0`):
  ```
  STAGE1-PARITY skipped-post-freeze: tests/ui/resolve/ui_tests.ax (axiom0 fails its own expectations)
  STAGE1-PARITY skipped-post-freeze: tests/ui/typeck/bug_float_unsupported.ax
  STAGE1-PARITY OK json_checked=23 run_checked=12
  ```
  The whole `selfhost/stage1` group is these 3 tests, all PASS. Compared set: only `ui_tests.ax` and the already
  skipped T547 float file are skipped; no pattern is starved.
- Acceptance wording "still 3 compared `tests/ui/resolve` files" cannot hold: `tests/ui/resolve/*.ax` has only 2
  non-helper files (`test_span.ax`, `ui_tests.ax`), so before T428m the sample was 2 and after the skip it is 1
  (`test_span.ax`, still compared). The starvation guard (0 compared files) is not hit. Decision: no change to the
  per-pattern count or to the resolve tests (out of scope: splitting ui_tests.ax).
- Mutation (scratch driver `%TEMP%/t548_mut.py` monkeypatching `run_cmd` for the axiomc1 `check --json` output only;
  nothing in the tree changed): `python t548_mut.py extra build/axiom0.exe <tmp> .` and `... fewer ...` ->
  `FAIL [step2:check-json]: check --json mismatch on tests/ui/parse/bug_struct_no_name.ax (rc0=1 rc1=1)`; the skip
  list is the same as the unmutated run (the rule never reacts to axiomc).
- First `stage1_bootstrap.test` run in the snapshot failed with a Python traceback after exactly ~600 s: this was the
  cold bootstrap of axiomc1 (`run_cmd(..., timeout=600)` in step 1) on the loaded machine, before any step-2 code
  ran. With axiomc1 built it passes in ~3 min. Not changed here.

### Follow-ups
1. `tools/bootstrap.py` cold start can exceed the 600 s `run_cmd` timeout of step 1 in `stage1_oracle.py` on the
   shared machine (the test's own `timeout: 900`); a fresh snapshot without a prebuilt axiomc1 then fails in step 1
   with a `TimeoutExpired` traceback. Candidate for a follow-up (raise step-1 timeout to match, report it as a step-1
   failure instead of a traceback).
2. gcc 16.1 (`-Werror=stringop-truncation`) breaks the plain Release configure of frozen axiom0 sources; builds need
   `-Wno-error=stringop-truncation` (CMake flag change is a harness/CMakeLists matter, not this task).

## Files changed
- tests/selfhost/stage1/stage1_oracle.py
- tests/selfhost/stage1/qa_t547_post_freeze_edges.py
- _workspaces/baseline-failures.txt

STATUS: COMPLETE round=0
