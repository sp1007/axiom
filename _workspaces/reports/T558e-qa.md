# T558e — QA Gate Report

## Round 0

### Checks performed & evidence
1. **Task changes check** (from repo root):
   - `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T558e` -> exit 0, no `REFUSED` lines. Stages: `_workspaces/reports/T558e-report.md`, `compiler/types/check/calls.ax`, `compiler/types/check/coercion.ax`, `compiler/types/check/derive_ops.ax`, `tests/run/derive_trait_method/derive_and_ops.ax`, `tests/ui/derive_trait_method/ambiguous_call_err.ax`, `tests/ui/derive_trait_method/inherent_only_err.ax`.
   - Scope check: all compiler edits are under `compiler/types/check/` (owned in `paths:`), no edits under `bootstrap/axiom0/`, `docs/`, or shared harness files.

2. **Snapshot & fixed-point verification** (`build-snap-T558e/`):
   - Refreshed from HEAD `19e9972` + T558e's files + 2 QA adversarial tests; bundles regenerated: `47 generator(s), 163 file(s), 40.3s`.
   - `Get-FileHash build-snap-T558e/build/axiomc2_O1.exe, build-snap-T558e/build/axiomc3_O1.exe -Algorithm SHA256`:
     - Both `F9B6F058063B38E3AD1750FF4913FC1F228F59A3FB8F00AA638687FA6CF8BC53` (11,347,456 bytes) — `FIXED-POINT (O1) OK`.

3. **Full `taskgate.py` in `build-snap-T558e/`**:
   - Command: `python tools/taskgate.py --task T558e --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --cache-dir "D:/projects/compiler/new lang/_workspaces/artifacts/compiler-cache" --json-out _workspaces/artifacts/taskgate-T558e.json`
   - Planned: `315 ids (own 4, affected 280, smoke 38; deduplicated), 18 under selfhost/`.
   - Smoke seed: `1158716986` (`run/str/hello.ax`, `ui/typeck/type_unknown.ax`, `diff/002-arithmetic.ax`, plus 35 group picks).
   - Cache: `CACHED 0, miss 183, uncacheable 132, stored 168, dep_source exact, mismatch none`.
   - `archcheck`: `293 files scanned, 0 violations` (exit 0).
   - `smoke-check (tests/smoke.list)`: `OK; est. worst-case draw 91 s`.
   - `WEAK-NATIVE`: `19 in the run; 0 in the task's own/changed tests`.
   - `axtest`: `TOTAL 520 PASS 512 FAIL 3 SKIP 5 XFAIL 0` — the sole failing id was the initial draft of the QA adversarial test `run/derive_trait_method/copy_enum_ops.ax`, which erroneously expected a `@derive(Copy)` struct with only an inherent `clone` (no `impl Clone`) to satisfy `@derive(Clone)`. The compiler rightly emitted `AX_DERIVE_FIELD_BOUND`. All 314 other ids passed (0 baseline regressions).
   - Deferred to periodic full run (18 selfhost ids): `selfhost/backend/qa_backend_interp.ax`, `selfhost/backend/qa_backend_native.ax`, `selfhost/driver/qa_driver_full_interp.ax`, `selfhost/driver/qa_driver_full_native.ax`, `selfhost/drop/qa_drop_all.ax`, `selfhost/interp_opt/qa_interp_opt_interp.ax`, `selfhost/interp_opt/qa_interp_opt_native.ax`, `selfhost/lir/qa_lir_from_ax.ax`, `selfhost/mir/qa_mir_builder_and_drop.ax`, `selfhost/obj_link_driver/qa_obj_link_driver_diff.ax`, `selfhost/obj_link_driver/qa_obj_link_driver_smoke.ax`, `selfhost/opt/qa_opt_pipeline.ax`, `selfhost/own_mir_verify/qa_own_mir_diff_interp.ax`, `selfhost/own_mir_verify/qa_own_mir_diff_native.ax`, `selfhost/traits/qa_traits_solver_mono.ax`, `selfhost/typeck/qa_typeck_all.ax`, `selfhost/typeck_traits/qa_typeck_traits_all.ax`, `selfhost/verify/qa_verify_pipeline.ax`.

### memgate (`tools/memgate.py`, corpus small, milestone M2)

| workload | arenas MiB (vs baseline) | heap_peak MiB | rss MB (vs baseline) | cap | status |
|---|---|---|---|---|---|
| b1_hello_O0 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.8 (-6.1 %) | rss_mb<=32 | PASS |
| b1_hello_O1 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 11.0 (-6.0 %) | rss_mb<=32 | PASS |
| b2_json_fmt_O1 | 13.31 (-0.2 %) | 24.75 (+0.8 %) | 37.7 (-2.3 %) | rss_mb<=64 | PASS |
| b3_intrinsic_ops_O1 | 17.63 (+0.2 %) | 45.85 (+0.2 %) | 57.9 (-1.9 %) | rss_mb<=128 | PASS |
| b4_gen_large_O1 | 8.34 (+1.5 %) | 27.40 (+1.7 %) | 52.0 (-13.8 %) | rss_mb<=192 | PASS |

MEMGATE PASS (5 workload(s))

4. **Re-run after splitting adversarial `Copy` + inherent-only `clone` test**:
   - Split `CO`/`WCO` into `tests/ui/derive_trait_method/copy_inherent_clone_err.ax`, refreshed `build-snap-T558e/`.
   - `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --no-cache run/derive_trait_method ui/derive_trait_method`:
     - `WEAK-NATIVE 0`
     - `TOTAL 9 PASS 9 FAIL 0 SKIP 0 XFAIL 0` (exit 0).

5. **Harness check**:
   - `python .claude/skills/axiom-tasks/scripts/harness_check.py` (in `build-snap-T558e/`) -> `HARNESS OK` (exit 0; 1 non-blocking warning about optional PreToolUse `guard.py` hook).

6. **Native-evidence spot-proof (step 4a)**:
   - Mutated `// stdout: clone 101\n` -> `// stdout: clone 999\n` in `build-snap-T558e/tests/run/derive_trait_method/derive_and_ops.ax` only.
   - `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal --no-cache -j 1 run/derive_trait_method/derive_and_ops.ax` -> `TOTAL 3 PASS 0 FAIL 3` (all 3 legs `interp`, `native`, `native-O1` failed at byte 43: expected `clone 999`, got `clone 101`).
   - Restored file to exact original contents immediately in `finally`.

7. **Acceptance criteria summary**:
   - Derived `Clone`, `PartialEq`, `Ord`, `Hash` and binary operators (`==`, `!=`, `<`, `<=`, `>`, `>=`, `+`, `-`, `*`) select trait impl methods directly even with conflicting inherent methods (including generic member `G<M>`, generic wrapper `WP<T>`, `@derive(Copy)` with `impl Clone`, and derived enum `E`): PASS.
   - Ordinary call `a.eq(view(b))` with both candidates stays `AX_TRAIT_AMBIGUOUS_METHOD`; inherent-only member gives `AX_DERIVE_FIELD_BOUND`; `Copy` with only inherent `clone` gives `AX_DERIVE_FIELD_BOUND`: PASS.
   - `FIXED-POINT (O1) OK`, `MEMGATE PASS`, `archcheck` clean, `HARNESS OK`, `0 WEAK-NATIVE` on new tests: PASS.

### Findings
None.

### Code note (non-blocking)
- `dx_find_trait_method_impl` in `compiler/types/check/derive_ops.ax` scans `(*cx.hir).items` linearly; fine for current compile times and memory (`memgate PASS`, `b4_gen_large_O1` RSS `-13.8%`).

## Files changed
- tests/run/derive_trait_method/copy_enum_ops.ax
- tests/ui/derive_trait_method/copy_inherent_clone_err.ax

VERDICT: PASS round=0
