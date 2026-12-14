# T312 — Phase P12 gate: Numeric, floating point & SIMD — report (round 0)

## Summary
**PASS.** Phase P12 (`P12-numeric-floating-point-simd`) meets every exit criterion of epics `E12.1`–`E12.5` in `spec/ROADMAP.md` §3 and passes all governance, requirement-coverage, and full-suite checks inside the clean snapshot `build-snap-T312` (HEAD `dd1c4a8d`, freshly built stage-3 `axiomc2.exe` with `FIXED-POINT (O1) OK`, sha256 `4fd6f580cf218a0c5911f5769b27937a495d1585abd3baf5b7d3bf31b18b4f9f`, 11,618,304 bytes).

- All 56 dependencies of `T312` are in `_workspaces/tasks/done/`.
- All P12 conformance suites (`conformance/p12/**` + `run/numeric/mixed_expr_matrix/**`, `--no-cache -j 2`): `TOTAL 565 PASS 565 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`, `BASELINE OK`.
- Native-evidence mutation spot-proof (`e12_5_multiversioning/multiversion_abi_and_semantics.ax` in snapshot only, `exit: 83` → `84`): `TOTAL 3 PASS 0 FAIL 3` (`interp`, `native`, `native-O1`), restored byte-identically.
- Full test suite on `axiomc2.exe` (incl. all 108 IDs / 219 results of `tests/selfhost/**`): `TOTAL 8730 PASS 8694 FAIL 2 SKIP 34 XFAIL 0`. Both failures (`selfhost/stage1/stage1_bootstrap.test` load timeout; `run/async/oracle_aio_wait/timeout_zero_and_positive.ax` Windows 5 ms timer-tick jitter) passed 100% when re-run alone (`-j 1 --no-cache --timeout-scale 6`: `TOTAL 1 PASS 1` and `TOTAL 3 PASS 3`). Zero regressions outside `_workspaces/baseline-failures.txt` (empty).
- Governance checks: `reqcov.py --phase P12-numeric-floating-point-simd` (337 requirements, all `done`), `reqcov.py --strict` (`gaps: 0`, `COVERAGE OK`), `archcheck.py` (277 files, 0 violations), `harness_check.py` (`HARNESS OK`).

Full evidence and Vietnamese summary are in `_workspaces/reports/phase-P12-review.md`.

## Files changed
- tests/conformance/p12/README.md
- _workspaces/reports/phase-P12-review.md

## Tests
- Stage-3 build (snapshot `build-snap-T312`): `python tools/build_axiomc.py --out build --stage 3` → `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`, `BUILD-AXIOMC OK` (`sha256=4fd6f580cf218a0c5911f5769b27937a495d1585abd3baf5b7d3bf31b18b4f9f`).
- P12 conformance (`--no-cache -j 2`): `python tools/axtest.py --compiler build/axiomc2.exe --no-cache -j 2 --exclude-requires axiom0-internal --baseline _workspaces/baseline-failures.txt --json conformance/p12 run/numeric/mixed_expr_matrix` → `TOTAL 565 PASS 565 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`, `BASELINE OK`.
  - `conformance/p12/e12_1_integers`: 172 IDs, 472/472 PASS
  - `conformance/p12/e12_2_floating_point`: 5 IDs, 15/15 PASS
  - `run/numeric/mixed_expr_matrix`: 3 IDs, 5/5 PASS
  - `conformance/p12/e12_3_simd_vectors`: 9 IDs, 27/27 PASS
  - `conformance/p12/e12_4_simd_backend`: 12 IDs, 32/32 PASS
  - `conformance/p12/e12_5_multiversioning`: 8 IDs, 14/14 PASS
- Mutation spot-proof (snapshot): `conformance/p12/e12_5_multiversioning/multiversion_abi_and_semantics.ax` (`exit: 83` → `84`) → `TOTAL 3 PASS 0 FAIL 3` (`interp`, `native`, `native-O1`), restored exact.
- Full suite (snapshot): `python tools/axtest.py --compiler build/axiomc2.exe -j 2 --baseline _workspaces/baseline-failures.txt --exclude-requires axiom0-internal --cache-dir ../_workspaces/artifacts/axtest-cache --json` → `TOTAL 8730 PASS 8694 FAIL 2 SKIP 34 XFAIL 0`.
  - Solo re-run `selfhost/stage1/stage1_bootstrap.test` (`--no-cache -j 1 --timeout-scale 6`): `TOTAL 1 PASS 1`, `WEAK-NATIVE 0`.
  - Solo re-run `run/async/oracle_aio_wait/timeout_zero_and_positive.ax` (`--no-cache -j 1 --timeout-scale 6`): `TOTAL 3 PASS 3`, `WEAK-NATIVE 0`.
- Governance: `reqcov.py --phase P12-numeric-floating-point-simd` (337/337 `done`), `reqcov.py --strict` (`gaps: 0`, `COVERAGE OK`), `archcheck.py` (277 files, 0 violations), `harness_check.py` (`HARNESS OK`), `taskctl.py changes T312` (clean).

## Spec deviations
none

## Follow-ups
1. Remove stale `// native-after: T472` lines from `tests/typeck/simd/const_selector/const_array_selector.ax:4` and `tests/typeck/simd/const_selector/folded_expr_selector.ax:4` (both already compile and pass natively on `axiomc2.exe`; outside T312 `paths:`).
2. Raise the `aio_wait` timeout in `tests/run/async/oracle_aio_wait/timeout_zero_and_positive.ax:42` from 5 ms to ~25 ms to avoid Windows 15.6 ms clock-tick jitter causing `< 1 ms` wakeups under load.

STATUS: COMPLETE round=0
