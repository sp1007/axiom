VERDICT: PASS round=0

# T504f QA Report (round=0)

- **Task:** T504f — Fix: placed-fn call redirect uses one shared helper per module (linear code growth, no per-call-site chain)
- **Snapshot:** `build-snap-T504f/` (HEAD `221a6a1214bc`)
- **Files changed:** (none)

## 1. Diff & Acceptance Audit
- `compiler/lir/builder.ax`: `lb_redirect_placed_callee` emits a single `LIR_INST_CALL` to `__ax_redirect_placed_callee` when `placed_count > 0`, and returns `callee_v` unchanged when `placed_count == 0`, `fixed_unhosted`, or `hir == null`. `lir_build_placed_redirect_helper` builds `__ax_redirect_placed_callee(callee: usize) -> usize` once per module when `placed_count > 0` and returns `null` when `placed_count == 0`.
- `compiler/lir/mod.ax`: re-exports `lir_build_placed_redirect_helper`.
- `compiler/backend/session.ax`: `backend_lower_placed_redirect_helper_to_mc_checked` and `session_emit_objmodel_hir` emit `__ax_redirect_placed_callee` with `SYM_LOCAL` linkage.
- `compiler/driver/pipeline.ax`: `driver_emit_objmodel_filtered_ex` emits `__ax_redirect_placed_callee` with `SYM_LOCAL` linkage.
- `tests/run/unsafe/addr_native/dynamic_fn/qa_many_placed_call_sites.ax`: 64 dynamic placed functions called through function pointers from 64 indirect call sites; exact `stdout: sum=2080 ids=64\n`.
- **Symbol linkage check (`nm` on `--emit=obj`):**
  - `qa_many.obj`: `0000000000026500 t __ax_redirect_placed_callee` (`SYM_LOCAL`).
  - Control module with no non-literal placed fn (`no_placed.obj`): 0 occurrences of `__ax_redirect_placed_callee`.
- **SPEC-00 §9 & forbidden paths:** Compliant with `SPEC-00 §9`; 0 edits to `docs/`, `bootstrap/axiom0/`, `.claude/settings.json`, or generated bundles.

## 2. Stage-3 Fixed-Point Build (`build-snap-T504f/`)
Command: `python tools/build_axiomc.py --out build --stage 3`
- `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == bbc7cf800d2f4f3032a1cd6c4adc8134171d2de8ef076c9baea5f614d431d625` (10,126,848 bytes)
- `STAGE0-GUARD OK: axiomc1 and B produced byte-identical .exe on 6 smoke program(s)`

## 3. Targeted Tests, Timing, Linear Growth & Live Mutation Spot-Proof (`build-snap-T504f/`)
- **Targeted suites** (`run/unsafe run/ffi link/dll link/gnu_ld_t504 conformance/p13/e13_1_unsafe_ffi_addr` with `--exclude-requires axiom0-internal`):
  - `TOTAL 318 PASS 318 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`
- **Compile & link timing** (`build/axiomc2.exe` on `qa_many_placed_call_sites.ax`):
  - `-O0`: `0.531 s` (`< 5 s`), `stdout: sum=2080 ids=64`
  - `-O1`: `0.367 s` (`< 5 s`), `stdout: sum=2080 ids=64`
- **Linear object-size growth** (`build/axiomc2.exe build --emit=obj` for `N` placed fns x `N` indirect call sites):
  - `N = 16`: `0.119 s`, `39,057` bytes
  - `N = 32`: `0.158 s`, `77,169` bytes
  - `N = 64`: `0.412 s`, `153,425` bytes
  - `N = 128`: `1.334 s`, `306,013` bytes
- **Live mutation spot-proof** (`tests/run/unsafe/addr_native/dynamic_fn/qa_many_placed_call_sites.ax`):
  - Mutated `p0` return `1` -> `99`: `TOTAL 3 PASS 0 FAIL 3` (`interp`, `native`, `native-O1` failed with `sum=2178` vs `sum=2080`).
  - Restored byte-identically (`fc.exe /b`: `FC: no differences encountered`): `TOTAL 3 PASS 3 FAIL 0` (`WEAK-NATIVE 0`).

## 4. Taskgate (`build-snap-T504f/`)
Command: `python -u tools/taskgate.py --task T504f --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --cache-dir "D:/projects/compiler/new lang/_workspaces/artifacts/axtest-cache" --json-out _workspaces/artifacts/taskgate-T504f-qa.json`
- `own`: `3/3 PASS` (`WEAK-NATIVE 0`)
- `total (dedup)`: `835 PASS / 1 FAIL / 12 SKIP / 0 XFAIL` (`WEAK-NATIVE: 3 in the run; 0 in the task's own/changed tests`)
- `archcheck`: `252 files scanned, 0 violations`
- `smoke-check`: `OK; est. worst-case draw 28 s`
- Sole failure under `-j 2`: `selfhost/stage1/stage1_bootstrap.test` (`STAGE1 step4 timed out after 300 s (scale 1)` due to `-j 2` CPU contention). Re-run standalone (`-j 1`): `TOTAL 1 PASS 1 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`).

## 5. Repo Hygiene (main repo root)
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T504f`: 0 `REFUSED`
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`
