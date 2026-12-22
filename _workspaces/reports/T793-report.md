# T793 — automatic B6 gate (`--low-memory` self-build peak)

## Result
- `memgate --corpus full` has the workload `b6_selfbuild_low_memory`: cap 512 MB under M2 (`caps.json`), ratchet against
  `baseline.json` (307.8 MB, x1.15). A B6 that cannot be measured (no bundle, failed build, zero peak) is a FAIL.
- Measurement: one `build -O1 --low-memory` of the axiomc bundle (`--bundle`, else `dir_stage3_O1`/`dir_stage2_O1` next to
  the compiler), job-wide peak, via `tools/bootstrap.py run_stage_build` (holds the heavy-stage lock, AXS-MEM-009).
  `memgate.measure_selfbuild` is the single implementation; `certify.py` now calls it.
- B6 wall time / default self-build wall time (from the build log) is an information line only.
- `warn` map in `caps.json`: B5 above 970 MB prints a WARN line, no verdict. Task gates still run B1-B4 only.
- `fullrun.py`: `memgate` passes `--build-log-low-memory` / `--bundle` through, records `b6_pass`; new sweeps carry
  `b6_required`, and `finish --clean` is refused without a passing B6. Same step for both tiers and phase gates.

## Evidence (snapshot build-snap-T793, compiler sha256 1818f366b704b58b, `build_axiomc.py --stage 3 --opt O1`, B==C)
- Real full gate (`_workspaces/T793_memgate_full.log`, `.json`): MEMGATE PASS (8 workloads); B6 307.8 MB <= 512,
  754.9 s = 1.42 x default (529.8 s); B5 912.8 MB; B1-B4 within the ratchet. It ran with a scratch copy of the baseline and
  `--update-baseline` to record the then missing B6 number; only the B6 entry was copied into `baseline.json`.
- Mutation proof on the measured numbers (read back through build logs): cap 200 MB -> `MEMGATE FAIL` (rc 1); baseline
  -20 % (246.2 MB) -> `MEMGATE FAIL` (rc 1, +25.0 %); B5 980 MB -> WARN, PASS.
- `axtest tests/perf/memory`: 22/22 PASS (new `b6_gate/`, and T790's `m2_caps` with the new cap and baseline).
- `tools/tests/memgate/run_selftests.py`: 65/65. `selftest.py`: 161/161 (new `test_e`, 7 checks on the fullrun step).
- `harness_check.py`: OK. `archcheck.py`: 0 violations. `certify.py --summary-only` on the T790 CSV: PASS.
  After those runs only one help string of `fullrun.py plan` changed (selftest's matched text is unaffected).

## Decisions
- A `--low-memory` build log has the same `STAGE ... OK` lines as a default one (`bootstrap.py` is outside this task), so it
  is named explicitly (`--build-log-low-memory`) instead of being detected; it is never read for B5.
- Log records with a zero peak (stage reused from the cache) are no longer measurements. Before, a log with every stage
  reused gave B5 = 0 MB and PASS; now it FAILS. The sweep's build must really compile at least one of SEED-A/STAGE2/STAGE3.
- B6 is measured once (13 min); the 15 % RSS tolerance covers it, and T790 saw 307.1 MB in three of three runs.

## Follow-ups (outside `paths:`)
- `.claude/agents/axiom-qa.md` and the `axiom-tick` skill say the full corpus "adds B5"; they should say B5 and B6, and that
  the sweep's memgate now takes about 13-18 min more.

## Files changed
- tools/memgate.py
- tests/perf/memory/corpus.json
- tests/perf/memory/caps.json
- tests/perf/memory/baseline.json
- tests/perf/memory/certify.py
- tests/perf/memory/b6_gate/b6_gate.test
- tests/perf/memory/b6_gate/check_b6_gate.py
- .claude/skills/axiom-tasks/scripts/fullrun.py
- .claude/skills/axiom-tasks/scripts/selftest.py
- _workspaces/reports/T793-report.md

STATUS: COMPLETE round=0
