# T794 report

## Summary
Option (a), applied per function instead of per module. For stage 1 only, the bodies of functions that a compiler build
never executes are replaced by a loud stub (prints `axiomc1: stage-1 stub reached #<id>`, exit 97). Stage 2 and 3
compile the complete bundle. Stage-1 peak commit falls from 4274.8 MB to 3156.9-3160.0 MB, and `axiomc2.exe` is
byte-identical.

The bundle already contained no lsp/fmt/docgen/pkg/refactor/registry/sdk/conformance modules, so whole-module stubbing
of tool commands had nothing to remove. Memory follows function bodies (typeck ends near 800 MB, own near 2900 MB,
mono near 3050 MB, MIR build/codegen peaks at about 4.27 GB). Option (b) was not needed.

## What changed
- `tools/bootstrap.py`: function scanner, `reduce_bundle`, `--stage1-bundle full|reduced` (default `full`),
  `--record-stage1-stubs --seed <axiomc2>` (coverage of an instrumented compiler over self-builds and the smoke set).
  A reduced stage 1 gets its own input-manifest flag, so it is never reused where a complete one is expected.
- `tools/build_axiomc.py`: passes `reduced` by default; `--full-stage1-bundle` or `--trust-root` give `full`; a failure
  the reduction can explain is retried once with the complete bundle, with a WARNING.
- `tests/perf/memory/stage1_stubs.txt`: the generated list (2489 functions, 35 % of body bytes).
- `tests/perf/memory/caps.json`: early warning for `b5_axiom0_stage1` at 4400 MB (memgate already prints `warn` levels).
- `tests/perf/memory/baseline.json`: `b5_axiom0_stage1` lowered 4014.4 -> 3160.0.
- `tests/build/stage1_bundle`: `stub_mechanism` (seconds) and `reduced_compiler` (about three self-builds, 35-50 min;
  timeout 5400 s).

## Measurements (axiom0 -> axiomc1, one heavy build at a time, 2026-12-22, HEAD ca4bba6)
| Bundle | functions stubbed | bytes | peak commit MB | saved MB |
|---|---|---|---|---|
| complete | 0 | 9,893,601 | 4274.8 | - |
| only compiler.backend + lir + target + link | 1065 | 9,077,188 | 3934.0 | 341 |
| only compiler.interp + interp_opt | 447 | 9,353,306 | 4032.1 | 243 |
| only compiler.mir | 370 | 9,332,513 | 4067.7 | 207 |
| only compiler.opt + verify | 259 | 9,526,919 | 4123.8 | 151 |
| only compiler.driver | 105 | 9,777,397 | 4211.3 | 64 |
| only compiler.own | 139 | 9,744,868 | 4213.6 | 61 |
| only compiler.types | 104 | 9,765,384 | 4222.9 | 52 |
| all groups (reduced bundle) | 2489 | 7,213,085 | 3156.9 / 3160.0 | 1118 |

## Acceptance evidence (in build-snap-T794/build)
- Seeded run `build_axiomc.py --out build-guard --seed build/axiomc2.exe --stage 3` (`build/b_seeded.log`):
  STAGE1 peak_commit 3160.0 MB; `FIXED-POINT (O1) OK` (ca3e0393...); `STAGE0-GUARD OK` on 6 smoke programs.
- Full chain with the reduced bundle, stage 3 (`build/a.log`): STAGE1 peak_commit 3156.9 MB, `FIXED-POINT (O1) OK`.
  (`STAGE0-GUARD` is printed only by the seeded mode.)
- Full chain with `--full-stage1-bundle --stage 2` (`build/c_full.log`): STAGE1 4274.8 MB;
  `axiomc2.exe` sha256 ca3e0393deb1b1f4abc741cd79791dfcb7954f276b8ca4e7c3e2e876b8187a2c, identical to the reduced chain.
- `tools/tests/memgate` 65 OK, `tools/tests/build_axiomc` 46 OK.

## Test results (round 0)
In `build-snap-T794` (HEAD ca4bba6 + this change set), compiler `build-guard/axiomc2.exe`, log `build/t794_tests.log`:
- `axtest -j 1 --no-cache tests/build/stage1_bundle tests/perf/memory/m2_caps tests/selfhost/stage1`:
  TOTAL 6 PASS 6 FAIL 0 SKIP 0 XFAIL 0, WEAK-NATIVE 0.
- `tools/archcheck.py`: 0 violations. `tools/tests/memgate` 65 OK, `tools/tests/build_axiomc` 46 OK.
- Not run here: the rest of the suite (gate scope).

## Round 1 (QA findings)
- F1: `run_with_stage1_fallback` retries only when `bootstrap.stage1_stubbed_count` > 0 (set by `bootstrap.main`).
  `tests/tools/build_axiomc_fallback` is unchanged and passes; `check_stub_mechanism.py` has a zero-stub case.
- F2: `stage1_oracle.py` copies the input manifest with the prebuilt axiomc1 and asks for the bundle recorded in it, so
  step 1 reuses the binary (HEAD copied no manifest, so it rebuilt axiomc1 with axiom0 on every run; my round-0 text
  "before T794 it reused the prebuilt one" was wrong). The step limit of the default run is unchanged (600 s).

  | Step | before | default run now | `--full` (new `full_stage1_parity.test`, sweeps) |
  |---|---|---|---|
  | 1 | axiom0 rebuilds the complete axiomc1 | manifest check, reuse of the build's axiomc1 | complete rebuild (limit 1800 s) |
  | 2 `check --json` vs axiom0 | axiomc1 | axiomc2 | axiomc1 |
  | 3 build status, runtime vs axiom0 | axiomc1, axiomc2 | axiomc2 (axiomc1 status too unless it reaches a stub) | axiomc1, axiomc2 |
  | 3 obj/exe bytes axiomc1 vs axiomc2 | every build | 24 of 72: every `.exe` build of the run sample that reaches no stub, and all 12 smoke-set `.exe` builds (required); no `.obj` | every build |
  | 4 axtest slices | one on axiomc1, one on axiomc2 | both on axiomc2 | one on axiomc1, one on axiomc2 |

  Everything the default run no longer proves (the axiom0-compiled complete compiler on diagnostics, slices, `.obj`
  bytes and every sample) is proven by `full_stage1_parity.test`. In the reduced compiler every `--emit=obj` build
  reaches a stub, because no compiler build emits an object file that way. A percentage floor I tried first failed the
  gate (12 of 48 compared); it was replaced by the exact smoke-set rule.
- F3: `reduced_compiler.test` has `nocache:` and no `compiler`/`std` in `cache-inputs:`; `axtest.py --affected
  compiler/own/move.ax std/core/iter/iter.ax` selects neither it nor `full_stage1_parity.test` (only
  `stub_mechanism.test`, seconds). Both run in every sweep. Who regenerates a stale list is stated in the test header and
  in `tools/bootstrap.py`.
- memsched: `test_pre_t780_runner_sharing_the_cache_dir_keeps_peaks` is flaky independently of this task. It failed
  8/10 times with these tools and 10/10 with HEAD's `tools/`. It takes `HEAD:tools/axtest.py` as the "old" runner;
  since T780 that runner records peaks, so the assertion compares two measurements that differ by 0.1 MB. Needs a task
  (`tools/tests/memsched` is outside `paths:`).

### Round 1 evidence (`build-snap-T794`, HEAD d3ad6179, no compiler/std difference from ca4bba63)
- `build_axiomc.py --out build-guard2 --seed build/axiomc2.exe --stage 3` on the final tools (`build/r1_stage3.log`):
  STAGE1 peak_commit 3158.0 MB, `FIXED-POINT (O1) OK` (ca3e0393...), `STAGE0-GUARD OK` on 6 smoke programs.
- Task gate (`build/r1_taskgate.log`, `taskgate -j 2`, stage1 ids as `--extra`): TOTAL 99 PASS 98 FAIL 1, WEAK-NATIVE 0,
  no cache mismatch, wall 2967 s. `reduced_compiler` 2145 s and `full_stage1_parity` 728 s passed. The failure was
  `stage1_bootstrap.test` (the percentage floor above).
- After the fix in `stage1_oracle.py`, the only file changed since the gate: `selfhost/stage1` 3 of 3 PASS at the default
  scale (`build/r1_stage1.log`); `full_stage1_parity` and `stub_mechanism` 2 of 2 PASS (`build/r1_full.log`);
  `build/r1_oracle.log` shows `REUSED ... axiomc1.exe` and `axiomc1_builds_compared=24/72`.
  The whole gate was not repeated after this edit.
- `tools/tests/build_axiomc` 46 OK; `tests/tools/build_axiomc_fallback` and `qa_scanner_edges` PASS.
- `tools/tests/memsched`: the one failure is the pre-existing flaky test described above.


## Decisions and follow-ups
- A function not in the list (new or renamed) is kept, so a stale list costs memory, never correctness. A listed
  function that a compiler build starts to call (for example after T558a/T558b) ends in exit 97, the build falls back
  to the complete bundle with a WARNING, `reduced_compiler.test` fails, and the memgate ratchet on `b5_axiom0_stage1`
  fails (4.27 GB against a baseline of 3160 MB). Fix: `python tools/bootstrap.py --record-stage1-stubs --seed <axiomc2.exe>`.
  Re-check after T558a/T558b are accepted.
- The reduced axiomc1 is meant only for building the complete compiler. The `tests/conformance` and `tests/run`
  oracles that look for axiomc1 use it only when axiomc2 is absent.
- `reduced_compiler.test` (about 40 min) and `full_stage1_parity.test` run fresh in every sweep.

## Files changed
- _workspaces/reports/T794-report.md
- tools/bootstrap.py
- tools/build_axiomc.py
- tests/perf/memory/stage1_stubs.txt
- tests/perf/memory/caps.json
- tests/perf/memory/baseline.json
- tests/build/stage1_bundle/check_stub_mechanism.py
- tests/build/stage1_bundle/stub_mechanism.test
- tests/build/stage1_bundle/check_reduced_compiler.py
- tests/build/stage1_bundle/reduced_compiler.test
- tests/build/stage1_bundle/full_stage1_parity.test
- tests/selfhost/stage1/stage1_oracle.py
- tests/build/stage1_bundle/check_scanner_edges.py
- tests/build/stage1_bundle/qa_scanner_edges.test

STATUS: COMPLETE round=1
