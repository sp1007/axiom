# T558u Report — CI fix: `AX_CAP_OUTLIVES_OWNER` regression (T558n) + `ui/linux_target` update (T651j)

## Summary
1. **`AX_CAP_OUTLIVES_OWNER` regression (`2aec0dac` / T558n):**
   - Root cause was in [init.ax](file:///d:/projects/compiler/new%20lang/compiler/own/init.ax) inside `rv_type_has_mut_view_container_vis` (`TY_CLOSURE` branch, lines 3138–3173), not `compiler/own/cap.ax`.
   - `2aec0dac` replaced the fixed `depth` counter with a shared visited list `vis: mut_view<SmallU32List>`.
   - Unlike every other branch in `rv_type_has_mut_view_container_vis` (which immediately returns `true` on a hit), `TY_CLOSURE` checks whether any capture contains `mut_view<C>`, sets `has_cap_dst = true; break;`, and then continues to check `ret_v` with the same `vis`.
   - When a closure both captures `mut_view<Holder>` and returns `mut_view<Holder>` (or `(i32, mut_view<Holder>)`), `small_u32_enter(mut_view(*vis), TypeId(mut_view<Holder>))` rejects `mut_view<Holder>` during the return-type check because the capture check already inserted it, so `rv_type_has_mut_view_container_vis` falsely returned `false`. This dropped `AX_CAP_OUTLIVES_OWNER` in `ho_closure_ret_mut_view_outlives.ax` and `qa_t514r_ho_closure_tuple_mut_view_ret_outlives.ax`.
   - Fix: save `let saved_len = vis.len;` before the capture loop and, after confirming `has_cap_dst`, pop entries pushed by the capture check (`while vis.len > saved_len { small_u32_pop(mut_view(*vis)); }`) before checking `ret_v`. This introduces no fixed-depth cutoff, performs zero heap allocations, preserves DAG deduplication inside each sub-check, and keeps outer-ancestor cycle protection intact.
   - Audited all other `small_u32_enter` / `small_usize_enter` call sites in `compiler/own/*.ax`; no other branch reuses `vis` across independent sub-checks after swallowing a match.

2. **`ui/linux_target` update (`9c05e2a3` / T651j):**
   - Removed the 6 `REFUSED` entries enabled by T651j in [linux_target.py](file:///d:/projects/compiler/new%20lang/tests/ui/linux_target/linux_target.py):
     - `thread_local_static`
     - `thread_intrinsic`
     - `thread_through_std`
     - `thread_in_static_table`
     - `thread_std_in_static_table`
     - `thread_in_repeat`
   - Kept all remaining `AXS-ELFS-058` rejections (`fiber`, `aio`, `@link`, `extern "C"`, `@at`, `--panic unwind`, artifact kinds, etc.) intact.

## Files changed
- compiler/own/init.ax
- tests/ui/linux_target/linux_target.py

## Verification (in `build-snap-T558u/`, HEAD `3cfc004` + T558u changes)
- Snapshot refresh: `python .claude/skills/axiom-tasks/scripts/taskctl.py snapshot T558u` — 2 changed files, 47 generators / 163 bundle files regenerated.
- Stage-3 build (`build_locked.py -- python tools/build_axiomc.py --stage 3 --out build --cache-dir _workspaces/artifacts/compiler-cache`):
  - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == b5c51d58d85dff6953aecafb048822e993549b61cc2318f6b93f74720abe7963 (11340800 bytes)`
  - `STAGE0-GUARD OK: axiomc1 and B produced byte-identical .exe on 7 smoke program(s) (O1, incl. Xin chào thế giới)`
  - `BUILD-AXIOMC OK`
  - Note: reduced stage-1 bundle hit stub `#00606` and automatically fell back to the complete bundle (pre-existing/unrelated to T558u; stub list left untouched).
- Targeted `axtest.py` (`ui/cap_store_via_mut_view`, `ui/checker_limits`, `run/checker_limits`, `ui/linux_target`, `selfhost/own_mir_verify`):
  - `TOTAL 50 PASS 50 FAIL 0 SKIP 0 XFAIL 0`
- Smoke `axtest.py --smoke` (seed `1539340236`):
  - `TOTAL 56 PASS 56 FAIL 0 SKIP 0 XFAIL 0`
- `python tools/archcheck.py`:
  - `archcheck: 293 files scanned, 0 violations`
- Did not run full `taskgate.py` during impl per `AGENTS.md`.

STATUS: COMPLETE round=0
