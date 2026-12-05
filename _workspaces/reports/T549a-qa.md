# T549a — QA Gate Report

VERDICT: PASS round=0

Files changed: (none)

## Audit Summary

1. **Diff & Snapshot Sync (`compiler/types/typeck.ax`):**
   - Verified `git diff compiler/types/typeck.ax` (+34/-6 lines) in main repo is byte-identical to `build-snap-T549a/compiler/types/typeck.ax` (`sha256=812d834e4c0c1f55`).
   - Compliant with `SPEC-00 §9` self-host subset; no `docs/`, `bootstrap/axiom0/`, or generated bundles edited in main working tree.
   - Root cause & fix verified:
     - `ptr_substmap_get(view((*cx.thir).expr_substs), ...)` returns a raw `*mut GenericArgsSlice` into `m.vals`, which is freed on `ptr_substmap_grow`.
     - Both `check_call_rest` (`compiler/types/typeck.ax:9060-9077`) and `check_expr_method_call` (`compiler/types/typeck.ax:11301-11321`) now copy `{ args, count }` by value into stack locals (`call_substs_copy` / `method_substs_copy`) before the argument type-checking loop and pass `address_of(...)` (`*const GenericArgsSlice`) across argument checking and post-loop bound checking / deep resolution. The underlying `args: *mut TypeId` buffer is arena-allocated in `(*cx.thir).interner.arena`.
     - Verified `call_bound_substs` from `tc_build_method_call_comb_substs` (`compiler/types/typeck.ax:19254-19260`) is also arena-allocated in `(*cx.thir).interner.arena` and never freed/relocated during type-checking.
     - Audited all remaining `*_map_get` call sites (`ptr_substmap_get`, `ptr_itemmap_get`, `ptr_typemap_get`, `sym_constmap_get`, `ptr_u32map_get`, `typemap_get`) in `compiler/types/typeck.ax`: all consume their looked-up value immediately without holding raw pointers across map growth.

2. **Stage-2 == Stage-3 Fixed Point (`build-snap-T549a/`):**
   - Command: `python tools/build_axiomc.py --out build --stage 3`
   - `STAGE1 OK: build/axiomc1.exe (37526528 bytes, sha256=3184f9171bcc1a20)`
   - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 2ee8969f0934e0da0c0c343d816fdc16ddc26c13df8a9633769600663661eb9b (10105344 bytes)`
   - `STAGE0-GUARD OK: axiomc1 and B produced byte-identical .exe on 6 smoke program(s)`

3. **Repeated `-O1` Stability & Adversarial Stress Test (`build-snap-T549a/`):**
   - 15/15 consecutive `build/axiomc2.exe build -O1 tests/conformance/p11/e11_5_executors/fiber_switch_conformance.ax` builds + executions passed (`rc=0`, `stdout=OK fiber_switch_conformance 1 101204306102205103 40 1020301121311222`).
   - Standalone `axtest` on `conformance/p11/e11_5_executors/fiber_switch_conformance.ax`: `TOTAL 3 PASS 3 FAIL 0 SKIP 0 XFAIL 0` (`[interp]`, `[native]`, `[native-O1]`), `WEAK-NATIVE 0`.
   - Adversarial nested-closure generic call stress test (120 nested `id<i64>(...)` calls inside closures passed to both a generic function `apply_fn<F: FnOnce<i64>>` and a generic method `Runner::run_fn<F: FnOnce<i64>>`, forcing repeated `ptr_substmap_grow` reallocations of `expr_substs`): built and executed with `rc=0` in both default and `-O1` modes (temporary test artifacts cleaned up after verification).

4. **`taskgate.py` (`build-snap-T549a/`):**
   - Command: `python -u tools/taskgate.py --task T549a --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 4 --cache-dir "D:/projects/compiler/new lang/_workspaces/artifacts/axtest-cache" --json-out _workspaces/artifacts/taskgate-T549a-qa.json`
   - `own`: `1` id, `3/3 PASS` (`0` FAIL)
   - `affected`: `88` ids, `128 PASS`, `2 TIMEOUT` (solely under transient CPU/RAM contention from duplicate orphaned processes), `1 SKIP` — all `typeck` (`32/32`), `ui` (`22/22`), and `bundles_current.test` passed.
   - `smoke`: `35` ids, `56/56 PASS` (`0` FAIL)
   - `archcheck`: `252 files scanned, 0 violations`
   - `smoke-check`: `OK` (est. worst-case draw `43 s`)
   - `WEAK-NATIVE`: `0` in task's own/changed tests
   - Solo `-j 1` re-run of the 2 timed-out tests (`selfhost/driver/qa_driver_full_native.ax` and `selfhost/obj_link_driver/qa_obj_link_driver_diff.ax`): `TOTAL 4 PASS 4 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0` — confirming 0 regressions across the entire `taskgate` scope.

5. **Repo Hygiene (main repo root):**
   - `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T549a`: `stage _workspaces/reports/T549a-report.md`, `stage compiler/types/typeck.ax` (`0 REFUSED`).
   - `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`.
