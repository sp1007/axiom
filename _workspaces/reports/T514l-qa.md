# T514l QA Gate

## Round 0

### Checks performed & evidence

1. **Change set & harness freeze (repo root)**:
   - `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T514l` — 0 `REFUSED` lines (17 files staged: report, `compiler/own/cap.ax`, `compiler/own/init.ax`, 12 UI tests, 1 run test, `tools/affected_map.txt`).
   - `python .claude/skills/axiom-tasks/scripts/harness_check.py` — `HARNESS OK`.
   - `python tools/axtest_affected.py --check-map` (in `build-snap-T514l`) — `MAP-CHECK OK` (2 `MAP-NOTE`s for the two untracked new test dirs).
   - `python tools/archcheck.py` (in `build-snap-T514l`) — `270 files scanned, 0 violations`.
   - Report last line verified: `STATUS: COMPLETE round=0`.

2. **Per-task gate suite (`build-snap-T514l/`)**:
   Command:
   ```
   python tools/taskgate.py --task T514l --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal --cache-dir ../_workspaces/artifacts/axtest-cache -j 2 --json-out _workspaces/artifacts/taskgate-T514l.json
   ```
   Output summary:
   - Planned: 215 ids (own 13, affected 179, smoke 36; deduplicated), 13 under `selfhost/`; 15 heavy selfhost ids deferred to periodic full run.
   - Smoke: `seed=805129387`, always `run/str/hello.ax`, `ui/typeck/type_unknown.ax`, `diff/002-arithmetic.ax`, plus 33 group picks (`smoke-check: OK`).
   - Cache: `CACHED 187, miss 23, uncacheable 35, stored 22, dep_source exact, verification sample seed=1628732453 n=20 of 157 hits, mismatch none, rejected {}, producer snapshot`.
   - `WEAK-NATIVE: 30 in the run; 0 in the task's own/changed tests`.
   - `archcheck`: clean (`270 files scanned, 0 violations`).
   - `axtest`: `TOTAL 302 PASS 299 FAIL 3 SKIP 0 XFAIL 0` (exit 1).
   - Baseline (`_workspaces/baseline-failures.txt`): **NEW FAILURES: `run/closure/qa_mixed_captures.ax`** (fails in `[interp]`, `[native]`, `[native-O1]`).
   - Tool self-tests: `tools/tests/taskgate` PASS (54 tests); `tools/tests/axtest` FAIL (147 tests, 1 failure: `tools/tests/axtest::test_cache_qa.AffectedMapTargetsTracked.test_targets_are_tracked` — see Note below).
   - `TASKGATE T514l exit=1`.

3. **Native-evidence check (step 4a)**:
   - `tests/run/cap_proj_dest_aggregate/proj_dest_and_aggregates_ok.ax` uses `// test: run` (interp, native, native-O1) with exact `// stdout:` (12 lines) and non-zero `// exit: 36` (`WEAK-NATIVE 0`).
   - Spot-proof mutation in `build-snap-T514l/`: changed `// exit: 36` to `// exit: 37`, ran `python tools/axtest.py --compiler build/axiomc2.exe --filter run/cap_proj_dest_aggregate/proj_dest_and_aggregates_ok.ax --no-cache --verbose` -> `TOTAL 3 PASS 0 FAIL 3` (`[interp]`, `[native]`, `[native-O1]` all reported `exit code 36, expected 37`), then restored original bytes.

4. **Adversarial & boundary tests added (step 5)**:
   Added 5 UI tests covering seams not tested by the engineer:
   - `qa_enum_two_views_outlives.ax`: enum variant aggregate of two views (`TwoViews.Both(view(y), view(x))`) with first owner dying (`AX_CAP_OUTLIVES_OWNER`).
   - `qa_weak_update_keeps_older_cap_conflict.ax`: weak update (`p.b = first(view(y))`) keeps older capability `view(x)` alive on `p`, rejecting `x = 9u32` with `AX_CAP_CONFLICT_MUT`.
   - `qa_proj_dest_closure_capture_outlives.ax`: closure capturing `view(y)` called into projected destination (`h.v = c()`) -> `AX_CAP_OUTLIVES_OWNER`.
   - `qa_proj_dest_field_fnptr_outlives.ax`: projected fn-pointer field call into projected destination (`h.v = (ops.f)(view(x), view(y))`) -> `AX_CAP_OUTLIVES_OWNER`.
   - `qa_weak_update_nine_caps_overflow.ax`: holder with 8 distinct views receives a 9th view via projected field write (`h.extra = view(y)`), forcing `cap_fast_weak_add` overflow widening past width 8 -> `AX_CAP_OUTLIVES_OWNER`.
   - All 5 adversarial tests + all 12 engineer UI tests + `proj_dest_and_aggregates_ok.ax` (3 modes) passed in `build-snap-T514l/`:
     `python tools/axtest.py --compiler build/axiomc2.exe --filter cap_proj_dest_aggregate --no-cache --verbose` -> `TOTAL 20 PASS 20 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`).

### Findings

1. **F1 (Blocker — existing test rejected by new rule): `tests/run/closure/qa_mixed_captures.ax:20:8` fails with `AX_CAP_CONFLICT_READ` in `[interp]`, `[native]`, `[native-O1]`**
   - **Expected**: `taskgate.py` passes with 0 new failures outside `_workspaces/baseline-failures.txt`.
   - **Actual**:
     ```
     error[AX_CAP_CONFLICT_READ]: cannot create a read view because the place is mutably viewed
      --> tests/run/closure/qa_mixed_captures.ax:20:8
        |
     20 |     if b != 25 { return 2; }
        |        ^
     ```
   - **Repro**: `cd build-snap-T514l && python tools/axtest.py --compiler build/axiomc2.exe --filter run/closure/qa_mixed_captures.ax --no-cache --verbose`
   - **Root cause & analysis**: `tests/run/closure/qa_mixed_captures.ax` (written in T057) constructs a closure `c` capturing `(view(a), mut_view(b), view(s))`, calls `c(5)` at line 18, reads `b` directly at line 20 (`if b != 25`), and calls `c(5)` again at line 22. Before T514l, multi-view aggregates (including closure environments) kept only the last operand (`view(s)`), silently dropping `mut_view(b)`. With T514l's fix (SPEC-11 AXS-CAP-010, ADR-0059 A3), `c` retains `mut_view(b)` until its last use at line 22, so the direct read of `b` at line 20 legitimately triggers `AX_CAP_CONFLICT_READ` (SPEC-11 AXS-CAP-011, ADR-0059 D3).
   - **Important**: **Do NOT weaken T514l's rule to admit `qa_mixed_captures.ax`** — the compiler diagnostic is semantically correct. However, `tests/run/closure/qa_mixed_captures.ax` is outside T514l's `paths:` and is not in `_workspaces/baseline-failures.txt`, so T514l cannot be accepted while the suite is red. The architect must either update `tests/run/closure/qa_mixed_captures.ax` (e.g., check `b` only after `c`'s last use or split the closure scope) via a fix task / path grant before T514l is re-gated. (Note: the engineer's report missed this because it ran `--filter ui/closure` without `run/closure`.)

### Notes & Follow-ups

- **Snapshot artifact in `tools/tests/axtest`**: `test_cache_qa.AffectedMapTargetsTracked.test_targets_are_tracked` failed in the uncommitted snapshot because `tests/ui/cap_proj_dest_aggregate` and `tests/run/cap_proj_dest_aggregate` are newly added (untracked by `git ls-files tests` until commit). Not a T514l defect; once committed, `test_targets_are_tracked` will pass. Follow-up for QA/tooling: `test_targets_are_tracked` in `tools/tests/axtest/test_cache_qa.py` could also accept targets present on disk in an uncommitted task snapshot (or `taskgate.py` can treat untracked targets belonging to the task's own `paths:` as expected).
- **Compiler implementation audit**: No compiler defects found in `compiler/own/cap.ax` or `compiler/own/init.ax`. All 17 UI tests (12 engineer + 5 QA adversarial) and the 3-mode run test pass, `archcheck` is clean, and stage-3 fixed-point self-hosting passes with 0 `compiler/` or `std/` rejections.

## Files changed
- tests/ui/cap_proj_dest_aggregate/qa_enum_two_views_outlives.ax
- tests/ui/cap_proj_dest_aggregate/qa_proj_dest_closure_capture_outlives.ax
- tests/ui/cap_proj_dest_aggregate/qa_proj_dest_field_fnptr_outlives.ax
- tests/ui/cap_proj_dest_aggregate/qa_weak_update_keeps_older_cap_conflict.ax
- tests/ui/cap_proj_dest_aggregate/qa_weak_update_nine_caps_overflow.ax

VERDICT: FAIL round=0

## Round 1

### Checks performed & evidence

1. **Change set & harness freeze (repo root)**:
   - `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T514l` — EXIT=0, 0 `REFUSED` lines (24 files staged: `_workspaces/reports/T514l-qa.md`, `_workspaces/reports/T514l-report.md`, `compiler/own/cap.ax`, `compiler/own/init.ax`, `tests/run/cap_proj_dest_aggregate/proj_dest_and_aggregates_ok.ax`, `tests/run/closure/qa_mixed_captures.ax`, 17 UI tests under `tests/ui/cap_proj_dest_aggregate/` including all 5 Round 0 QA adversarial tests, and `tools/affected_map.txt`).
   - `python .claude/skills/axiom-tasks/scripts/harness_check.py` — `HARNESS OK` (exit 0).
   - Report last line verified: `STATUS: COMPLETE round=1`.

2. **Architect unblock (`e1375bd8`) verification on `tests/run/closure/qa_mixed_captures.ax`**:
   - Inspected `git diff -- tests/run/closure/qa_mixed_captures.ax` (identical in main tree and `build-snap-T514l/`): only line 20 (`if b != 25 { return 2; }`) was removed; `r1 == 65`, `r2 == 70`, and post-last-use `b == 30` are all preserved intact.
   - Soundness spot-check (in `build-snap-T514l/`): temporarily re-inserted `if b != 25 { return 2; }` at line 20 and ran `python tools/axtest.py --compiler build/axiomc2.exe --filter run/closure/qa_mixed_captures.ax --no-cache --verbose` -> `TOTAL 3 PASS 0 FAIL 3` (`[interp]`, `[native]`, `[native-O1]` all rejected with `error[AX_CAP_CONFLICT_READ]` at `tests/run/closure/qa_mixed_captures.ax:20:8`), confirming AXS-CAP-010/011 was not weakened.
   - Native-liveness spot-proof (in `build-snap-T514l/`): temporarily mutated `if b != 30 { return 4; }` -> `if b != 31 { return 4; }` and ran `python tools/axtest.py --compiler build/axiomc2.exe --filter run/closure/qa_mixed_captures.ax --no-cache --verbose` -> `TOTAL 3 PASS 0 FAIL 3` (`[interp]`, `[native]`, `[native-O1]` all exited with code 4, expected 0). Restored original bytes -> `TOTAL 3 PASS 3 FAIL 0` (`[interp]`, `[native]`, `[native-O1]`).

3. **Per-task gate suite (`build-snap-T514l/`, refreshed at HEAD `93604de6` + T514l's 24 changed files)**:
   Command:
   ```
   python tools/taskgate.py --task T514l --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal --cache-dir ../_workspaces/artifacts/axtest-cache -j 2 --json-out _workspaces/artifacts/taskgate-T514l.json
   ```
   Output summary:
   - Planned: 220 ids (own 19, affected 184, smoke 36; deduplicated), 13 under `selfhost/`; 15 heavy selfhost ids deferred to periodic full run (`selfhost/backend/qa_backend_{interp,native}.ax`, `selfhost/driver/qa_driver_full_{interp,native}.ax`, `selfhost/interp/qa_interp_all.ax`, `selfhost/interp_opt/qa_interp_opt_{interp,native}.ax`, `selfhost/obj_link_driver/qa_obj_link_driver_{diff,smoke}.ax`, `selfhost/opt/qa_opt_{pipeline,unit}.ax`, `selfhost/own_mir_verify/qa_own_mir_diff_{interp,native}.ax`, `selfhost/verify/qa_verify_{mir,pipeline}.ax`).
   - Smoke: `seed=1784431509`, always `run/str/hello.ax`, `ui/typeck/type_unknown.ax`, `diff/002-arithmetic.ax`, plus 33 group picks (`smoke-check (tests/smoke.list): OK; est. worst-case draw 32 s`).
   - Cache: `CACHED 154, miss 51, uncacheable 36, stored 50, dep_source exact, verification sample seed=1238018754 n=20 of 133 hits, mismatch none, rejected {}, producer snapshot`.
   - `archcheck`: clean (`271 files scanned, 0 violations`).
   - `axtest`: `TOTAL 307 PASS 307 FAIL 0 SKIP 0 XFAIL 0` (exit 0).
   - Baseline (`_workspaces/baseline-failures.txt`): `BASELINE OK`, `Failing ids: none`.
   - Tool self-tests: `tools/tests/taskgate` PASS (54 tests, 0 failures); `tools/tests/axtest` 147 tests, 1 expected uncommitted-snapshot failure (`test_cache_qa.AffectedMapTargetsTracked.test_targets_are_tracked` for the two untracked new test dirs `tests/ui/cap_proj_dest_aggregate` and `tests/run/cap_proj_dest_aggregate`, unchanged from Round 0).
   - `WEAK-NATIVE`: `31 in the run; 2 in the task's own/changed tests: run/closure/qa_mixed_captures.ax [native-O1] run/closure/qa_mixed_captures.ax [native]` (0 in T514l's own new run test `proj_dest_and_aggregates_ok.ax`). `qa_mixed_captures.ax` is a pre-existing T057 test returning `0` with no `stdout:`/`exit:`; per architect unblock `e1375bd8`, only the illegal line 20 was removed, and native liveness was proven via mutation above.

### Findings

None. Round 0 finding F1 is resolved cleanly per architect unblock `e1375bd8`.

VERDICT: PASS round=1
