# T578 Report — E14.1 Comptime result cache wired into the const evaluator

## Summary
Wired `compiler.driver.ctm_cache` into the production const evaluator (`compiler/interp_opt/session.ax`) and driver pipeline (`compiler/driver/opts.ax`, `compiler/driver/pipeline.ax`, `compiler/driver/stages/frontend.ax`, `compiler/driver/stages/inspect.ax`) to satisfy `REQ-CTM-041` and `SPEC-60 AXS-CTM-022`.

## Changes
- `compiler/driver/ctm_cache.ax`:
  - Added `ctm_cache_load_image` for persisted production images: rejects bad-magic and truncated images/frames as a whole (returns `false`, cache stays empty), while skipping individual entries whose payload checksum fails (increments `cache.corrupt`) so the damaged entry misses and recomputes without invalidating healthy entries. Kept `ctm_cache_deserialize` unchanged.
- `compiler/interp_opt/session.ax`:
  - Added `CtmEvalCacheCfg`, `ctm_eval_cache_cfg_empty`, `sess_hash_const_val`, `sess_ctm_add_sym_dep`, `sess_ctm_add_op_dep`, `sess_ctm_collect_deps` (order-independent deduplicated transitive dependency collection across const/static reads and callee MIR bodies via `CtmDigestSet`), `sess_type_has_ptr_inner` (prevents persisting raw pointers / nested `Str` / `view` / `mut_view` / `fn` / 128-bit scalars across processes), and `session_comptime_check_and_eval_cached`.
  - Updated `session_eval_const_expr_into` to compute `CtmKeyParts` (`compiler_semver`, `target_triple`, `target_features`, `safety_profile`, `callee_mir`, `type_universe`, `transitive_deps`, `canonical_args`, `cap_policy`, `external_inputs`), call `ctm_cache_lookup` + `ctm_decode_const_value` on hit (treating decode/checksum failure as a miss), and call `ctm_encode_const_value` + `ctm_cache_store` only on successful liftable evaluations (failures are never cached; uncacheable values increment `uncacheable`).
  - Kept `session_comptime_check_and_eval` signature-compatible by delegating to a local in-memory cache.
- `compiler/driver/opts.ax`:
  - Added `EMIT_COMPTIME_STATS` (`comptime-stats`).
  - Added `DriverOptions` fields and CLI parsing for `--comptime-cache=<dir>`, `--comptime-cap-policy=<val>`, and `--comptime-env=<val>`.
  - Added `host_env_get_in_arena` and `host_write_bytes_to_path` helpers.
- `compiler/driver/pipeline.ax`:
  - Added `ctm_cache_dir`, `ctm_cap_policy_str`, `ctm_env_str`, and `ctm_stats_{hits,misses,stores,uncacheable,rejected,corrupt}` to `PipelineCtx`.
  - Wired `pipeline_ctx_apply_opts` to copy CLI options and fall back to `AXIOM_COMPTIME_CACHE`, `AXIOM_COMPTIME_CAP_POLICY`, and `AXIOM_COMPTIME_ENV`.
- `compiler/driver/stages/frontend.ax`:
  - Loaded `<dir>/comptime.cache` (if configured and present) via `ctm_cache_load_image`, invoked `session_comptime_check_and_eval_cached`, recorded stats + `ctm_cache_bytes`, and persisted the serialized cache image via `ctm_cache_serialize` + `host_write_bytes_to_path`.
  - Note: used `address_of_mut(ctm_cache.entries) as *mut CtmCache` / `address_of_mut(ctm_arena.head) as *mut Arena` rather than `ptr_from_mut` to avoid an `axiom0` generic-mangling `AX_LINK_DUPLICATE_SYMBOL` on stage 1.
- `compiler/driver/stages/inspect.ax`:
  - Added `EMIT_COMPTIME_STATS` handler printing `comptime-cache: hits=<H> misses=<M> stores=<S> uncacheable=<U> rejected=<R> corrupt=<C>`.
- `tests/selfhost/driver/gen_driver_tests.py`, `tests/selfhost/interp_opt/gen_interp_opt_tests.py`:
  - Added `("compiler.driver.ctm_cache", "compiler")` before `("compiler.interp_opt.session", "compiler")` in `FULL_MODULES`.
- `tests/run/comptime_cache/cache_basic.ax`:
  - Positive run test (`modes: interp native`, exact `stdout: 15 21 100\n`, `exit: 0`) covering `comptime fn`, `const`, and `static` initializers.
- `tests/driver/comptime_cache/comptime_cache.test`, `tests/driver/comptime_cache/comptime_cache.py`:
  - End-to-end driver suite covering cold/warm hits, `AXIOM_COMPTIME_CACHE` env var, native/interp byte-identical parity, invalidations (transitive callee body, `const` it reads, `--target-features`, `--safety-profile`, `--comptime-env`, `--comptime-cap-policy`, unrelated item stays a hit), corruption (flipped payload byte -> per-entry corrupt/miss while sibling hits; truncated and bad-magic images -> `rejected=1`), and diagnostics not cached (`AX_CTM_PANIC`, `AX_CTM_STEP_LIMIT`).

## Verification (in `build-snap-T578/`)
- Stage-3 build (`build_axiomc.py --stage 3 --out build --cache-dir ../_workspaces/artifacts/compiler-cache`):
  - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == fc61a86860751aa5de90b543a177165f9e59f4df5d0fabe8f2903554774a78cb` (7221248 bytes)
  - `STAGE0-GUARD OK: axiomc1 and B produced byte-identical .exe on 7 smoke program(s) (O1, incl. Xin chào thế giới)`
  - `BUILD-AXIOMC OK`
- `axtest.py --compiler build/axiomc2.exe run/comptime_cache driver/comptime_cache`:
  - `TOTAL 4 PASS 4 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`)
- `axtest.py --compiler build/axiomc2.exe run/comptime_cache driver/comptime_cache selfhost/driver selfhost/interp_opt run/comptime ui/comptime` (prior to the two test-fixture-only edits in `comptime_cache.py`):
  - `TOTAL 149 PASS 147 FAIL 2 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`): all `selfhost/driver`, `selfhost/interp_opt`, `run/comptime`, `run/comptime_cache`, and other `ui/comptime` passed. Only `driver/comptime_cache/comptime_cache.test` failed (fixed & re-verified 4/4 above) and pre-existing `ui/comptime/static_err.ax` (`// requires: axiom0-internal`, fails when run under `axiomc2.exe` because `static` is now supported).
- `axtest.py --compiler build/axiomc2.exe --smoke`:
  - `TOTAL 59 PASS 59 FAIL 0 SKIP 0 XFAIL 0`
- `python tools/archcheck.py`:
  - `archcheck: 293 files scanned, 0 violations`
- Note: Per `AGENTS.md` impl-phase rules, full `taskgate.py` is deferred to the QA phase.

## Round 1 (QA Round 0 Fix)
Addressed both findings from `_workspaces/reports/T578-qa.md` while keeping the 2 adversarial tests added by QA in `tests/driver/comptime_cache/comptime_cache.py`:
1. **[BLOCKER] `memgate` regression on `b1_hello_O0`/`b1_hello_O1` (+17.89% / +17.64% heap_peak_bytes):**
   - `compiler/driver/stages/frontend.ax`: made `ctm_cache` / `ctm_arena` allocation lazy — when `--comptime-cache` is not set, `frontend.ax` no longer calls `ctm_cache_new(4096)` or allocates `pipe_lit` in `ctm_arena` (uses static `StrView` for `target_triple`).
   - `compiler/interp_opt/session.ax`: in `session_comptime_check_and_eval_cached`, returned early when `n_items == 0`, and otherwise lazily allocated a right-sized in-memory `CtmCache` (`max(64, n_items * 2)`) inside `eval_arena` and freed it before returning. `session_comptime_check_and_eval` delegates directly without pre-allocating a 1024-entry table.
2. **[MINOR] Empty 0-byte `comptime.cache` file:**
   - `compiler/driver/stages/frontend.ax`: removed `img_bytes.len > 0 &&` guard so an existing 0-byte `comptime.cache` hits `ctm_cache_load_image`'s `n < 16` check and sets `rejected = 1`.
   - `tests/driver/comptime_cache/comptime_cache.py`: added empty 0-byte image test case asserting `rejected == 1` and `hits == 0`.

### Round 1 Verification (in `build-snap-T578/`)
- Stage-3 build (`build_axiomc.py --stage 3 --out build --cache-dir ../_workspaces/artifacts/compiler-cache`):
  - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 0dc84f9c61b060e5298293637db6fe30beacd058128523231446a778259bf8a1` (7221760 bytes)
  - `STAGE0-GUARD OK: axiomc1 and B produced byte-identical .exe on 7 smoke program(s) (O1, incl. Xin chào thế giới)`
- `tools/memgate.py --corpus small --compiler build/axiomc2.exe --milestone M2`:
  - `MEMGATE PASS (5 workload(s))`
  - `b1_hello_O0`: `heap_peak_bytes=886379` (0.85 MiB, +0.1% vs baseline 885427) — PASS
  - `b1_hello_O1`: `heap_peak_bytes=887963` (0.85 MiB, +0.1% vs baseline 887307) — PASS
  - `b2_json_fmt_O1`: PASS; `b3_intrinsic_ops_O1`: PASS; `b4_gen_large_O1`: PASS
- `axtest.py --compiler build/axiomc2.exe run/comptime_cache driver/comptime_cache`:
  - `TOTAL 4 PASS 4 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`)
- `axtest.py --compiler build/axiomc2.exe --smoke`:
  - `TOTAL 57 PASS 57 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`)
- `python tools/archcheck.py`:
  - `archcheck: 293 files scanned, 0 violations`

## Files changed
- compiler/driver/ctm_cache.ax
- compiler/driver/opts.ax
- compiler/driver/pipeline.ax
- compiler/driver/stages/frontend.ax
- compiler/driver/stages/inspect.ax
- compiler/interp_opt/session.ax
- tests/driver/comptime_cache/comptime_cache.py
- tests/driver/comptime_cache/comptime_cache.test
- tests/run/comptime_cache/cache_basic.ax
- tests/selfhost/driver/gen_driver_tests.py
- tests/selfhost/interp_opt/gen_interp_opt_tests.py

STATUS: COMPLETE round=1
