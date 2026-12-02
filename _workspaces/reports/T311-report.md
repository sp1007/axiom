# T311 — Phase P11 gate: Concurrency & async — report (round 0)

## Summary (attempt 2, re-gate after T504b — final)
**PASS.** Re-gate on HEAD `450e97ca` with a freshly built stage-2 `axiomc2.exe` (sha256 `9da86461…f8f081`):
- P11 suites (`conformance/p11` + `perf/p11_executor*`): `TOTAL 205 PASS 205`, `WEAK-NATIVE 0`, BASELINE OK.
- Complete Tier-2 suite (`--no-cache -j 2 --exclude-requires axiom0-internal`, baseline check), **including all 219
  `tests/selfhost/**` ids**: 7503 ids / 7526 results = `PASS 7487 FAIL 2 SKIP 30 XFAIL 7`. Both failures were
  load-induced and PASS when re-run alone (`-j 1`, `--timeout-scale 6`): `perf/own_scaling/own_scaling.test` (wall-clock
  ratio 8.13 > 8.00 under 3 concurrent agents; alone 3/3 PASS, ratio 5.77) and `selfhost/stage1/stage1_bootstrap.test`
  (the oracle's internal fixed 300 s sub-timeout of its stage-1 axtest slice expired under load; alone PASS).
  No failing id outside `_workspaces/baseline-failures.txt` (empty) remains.
- `link/dll/gnu_ld_run.test` (attempt-1 blocker) now **PASS** (220 s).
- `reqcov.py --strict` gaps 0 / COVERAGE OK; `harness_check.py` HARNESS OK; `archcheck.py` 252 files, 0 violations.
Full evidence in `_workspaces/reports/phase-P11-review.md` §3–§5.

## Summary (attempt 1, historical)
Phase 11 meets every epic exit criterion (E11.1–E11.6): `tests/conformance/p11` + `tests/perf/p11_executor*` give
`TOTAL 205 PASS 205`, `WEAK-NATIVE 0` with `--no-cache` in interp, native and native-O1. E11.6: T428a–T428f replaced
the F1–F8 workarounds with direct-form tests; a QA test covering F1/F2/F6/F7 together was added and the README now
lists no remaining limits. `reqcov.py --strict` (gaps 0), `harness_check.py` (HARNESS OK) and `archcheck.py`
(252 files, 0 violations) exit 0.

The gate is **BLOCKED** (R9): the Tier-2 full run of the non-selfhost suite (`--no-cache -j 2`, 7248 ids) gives
`TOTAL 7248 PASS 7211 FAIL 1 SKIP 29 XFAIL 7` with one failing id outside the baseline, `link/dll/gnu_ld_run.test`,
caused by programs added by T504 (P13, axiom-backend; outside this task's paths). Details, repro and the full evidence
are in `_workspaces/reports/phase-P11-review.md` §3–§4.

## Work done
- Built the stage-2 compiler in `build-snap-T311` (`tools/build_axiomc.py`, `BUILD-AXIOMC OK`, sha256 `8b573293…aa682`).
- Ran the P11 suites and the full non-selfhost suite (`--no-cache -j 2`, baseline check).
- Fixed `e11_2_atomics/litmus_atomic_ptr_tagged_epoch.ax`, which had a SPEC-50 UB-06 violation exposed by the T542
  oracle detector (interp leg failed); now each thread function gets a capability for only its own field.
- Added `e11_6_async_io/direct_mt_taskgroup_io.ax` (two-worker `Executor`, live `TaskGroup`: `SocketAddr` +
  `SleepFuture` across `.await`, concurrent connects into the backlog of a busy server, slice I/O on `async fn` locals,
  `yield_now` spinners occupying both workers); mutation spot-proof: wrong expectation fails in all 3 modes.
- Rewrote `e11_6_async_io/README.md` (inventory, F1–F8 → fix task → direct test, "Implementation limits: None") and
  corrected stale workaround comments in four E11.6 tests (comments only).
- Wrote the phase summary `tests/conformance/p11/README.md` and the phase review.

## Blocking defects of attempt 1 (fixed by T504b `450e97ca`; `gnu_ld_run.test` PASS in attempt 2)
Failing id: `link/dll/gnu_ld_run.test` (GNU-ld cross-link oracle, `7/1246` cases), owner `axiom-backend`, introduced by
T504 (`b60c0f32`), not in `_workspaces/baseline-failures.txt`:
- B1 `.obj` references `__imp_<fn>` for a C-ABI function defined in the same program: `run/ffi/callback_qsort.ax`
  (`__imp_cmp_i32`), `run/ffi/callback_reentrant.ax` (`__imp_cmp_abs`), `run/ffi/opaque_handle.ax` (`__imp_twice`) —
  GNU ld: undefined reference.
- B2 `@addr` dynamic base+offset programs crash (`0xC0000005`) when linked by GNU ld, exit 0 when self-linked:
  `run/unsafe/addr_native/dynamic_base_offset.ax`, `qa_overlay_loop.ax`, `qa_text_overlay_intact.ax`,
  `run/unsafe/oracle_ub/roundtrip_dynamic_base_offset.ax`.
Repro: in a snapshot, `python tests/link/dll/gnu_ld_run_oracle.py build/axiomc2.exe <tmpdir> .`.

## Decisions
- `tests/selfhost/**` (219 ids) was started and then stopped once the BLOCKED verdict was certain (estimated 8–15 h at
  `-j 2` on the shared machine); the re-gate runs the complete Tier-2 suite including selfhost.
- The litmus fix is a test correction inside T311's paths (the detector is right per SPEC-50 AXS-UNS-014).
- Follow-up suggestion: the `compiler/interp` row of `tools/affected_map.txt` is too narrow (T542's gate missed
  `conformance/p11/e11_2_atomics`).

## Attempt 2 (re-gate after T504b) — work and evidence
- `taskctl.py snapshot T311`: HEAD `450e97ca` + 10 T311 files; 164 bundles regenerated (47 generators), OK.
- `python tools/build_axiomc.py --out build --root .` in the snapshot: `BUILD-AXIOMC OK`, FIXED-POINT (O1) B==C,
  STAGE0-GUARD OK (incl. Xin chào thế giới), size 9844224, sha256
  `9da864616c27b36c01217c30ba54d787098daedfa3fb18ef2407f03b04f8f081` (log `_workspaces/artifacts/T311-build-r2.log`).
- Resumable run: `sh _workspaces/artifacts/T311-r2-full.sh` (state, chunk id lists, per-chunk `.json/.err` and
  `progress.log` under `_workspaces/artifacts/T311-r2/`). 2026-12-02 22:27 → 2026-12-03 02:34.

| Chunk | Ids | Result |
|---|---|---|
| p11 (`conformance/p11`, `perf/p11_executor`) | — | TOTAL 205 PASS 205, WEAK-NATIVE 0, BASELINE OK |
| chunk-n00 | 2000 | TOTAL 2000 PASS 1982 SKIP 18 (axiom0-internal) |
| chunk-n01 | 2000 | TOTAL 2002 PASS 2001 FAIL 1 (`perf/own_scaling/own_scaling.test`, load) |
| chunk-n02 | 2000 | TOTAL 2001 PASS 2001 |
| chunk-n03 | 1284 | TOTAL 1284 PASS 1266 SKIP 11 XFAIL 7 |
| chunk-s00..s10 (selfhost) | 219 | 239 results: PASS 237, SKIP 1 (`selfhost/drop/drop_oracle.test`, axiom0-internal), FAIL 1 (`selfhost/stage1/stage1_bootstrap.test`, load) |

- Re-runs alone (snapshot, `python tools/axtest.py --compiler build/axiomc2.exe --no-cache -j 1 --timeout-scale 6 <id>`):
  `own_scaling.test` 3/3 PASS; `stage1_bootstrap.test` PASS (`WEAK-NATIVE 0`).
- own_scaling A/B (direct `own_scaling.py --units 200 --limit 8`, same window): HEAD ratio 5.77 (med 5.54);
  pre-T464 compiler `axiomc2_O1_8711c9902258254e.exe` (exact inputs of `f48fe77b`) ratio 8.20 (med 8.48) — no
  regression from T464/T504b; the single-shot wall-clock ratio is noise-prone near 8 (already noted in fullrun-2).
- Native evidence: `WEAK-NATIVE 0` on all 205 P11 results (131 weak-native results suite-wide are pre-existing, outside
  P11). Mutation spot-proof repeated on the new compiler: `direct_mt_taskgroup_io.ax` `bytes=36`→`37` →
  `TOTAL 3 PASS 0 FAIL 3` (interp/native/native-O1, `stdout differs at byte 43`), restored byte-identical (`cmp`).

## Follow-ups (architect; non-blocking)
1. Harden `tests/perf/own_scaling/own_scaling.py` (single wall-clock ratio, limit 8, fails at 8.13 under load; also seen
   in fullrun-2) — e.g. CPU time or a load-aware retry; and/or remove the remaining superlinear `mir_build` part.
2. `tests/selfhost/stage1/stage1_oracle.py:554` uses a fixed 300 s timeout for its inner axtest slices that does not
   follow `--timeout-scale`; under load it expires. Pass the scale through (e.g. env var) or raise it.
3. `tools/affected_map.txt` `compiler/interp` row — already filed as T449f.

## Files changed
- tests/conformance/p11/README.md
- tests/conformance/p11/e11_2_atomics/litmus_atomic_ptr_tagged_epoch.ax
- tests/conformance/p11/e11_6_async_io/README.md
- tests/conformance/p11/e11_6_async_io/direct_mt_taskgroup_io.ax
- tests/conformance/p11/e11_6_async_io/taskgroup_async_io.ax
- tests/conformance/p11/e11_6_async_io/tcp_multi_client_echo.ax
- tests/conformance/p11/e11_6_async_io/timers_with_io.ax
- tests/conformance/p11/e11_6_async_io/udp_burst_exchange.ax
- _workspaces/reports/phase-P11-review.md

STATUS: COMPLETE round=0
