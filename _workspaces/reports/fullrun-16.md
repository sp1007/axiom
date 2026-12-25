# Periodic Tier-1 sweep: fullrun-16

- Tier: `non-selfhost`, `--gate -j 2`, HEAD `b002fc69`, compiler `build-snap-fullrun-16/build/axiomc2.exe` (fixed point O1 OK, stage0 guard OK).
- 2026-12-24 21:38 to 2026-12-25 00:49. `TOTAL 9583 PASS 9538 FAIL 5 SKIP 33 XFAIL 7`; 2 of the results are timeouts. `CACHED 0 STORED 2769`.
- A first start ran 0 tests (wrong output redirection) and was discarded.

| id outside the baseline | in the sweep | alone |
|---|---|---|
| conformance/p12/e12_1_integers/generated_current.test | timeout 10.3 s of 10 s | PASS (0.6 s) |
| run/derive_bodies/qa_for_iterable_forms_err.ax | timeout 10.4 s of 10 s | PASS |
| perf/build_scaling/build_scaling_o1.test | FAIL | PASS |
| link/dll/gnu_ld_run.test | FAIL | FAIL, 2 of 1568 programs -> T799m |

The fifth failure, `build/stage1_bundle/reduced_compiler.test`, is in the baseline.

Memgate was not run for this sweep. `fullrun.py finish` (regressions, reference commit kept) is recorded, so the sweep is due again; it starts after T799m is accepted.
