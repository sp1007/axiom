# T558t Report — Auto-include `compiler.types.layout` and `compiler.types.check.reflect` for `compiler.own.{cap,init,unsafe,unsafe_ck}`

## Summary
- Added `OWN_REFLECT_TRIGGERS`, `OWN_REFLECT_DEPS`, and `_expand_own_reflect_deps(names, files)` in `tests/selfhost/bundle_common.py`, invoked in `assemble_compiler_modules(...)` immediately after `_expand_split_submodules(names, files)` and after `find_duplicate_modules(...)`.
- Whenever a normalized module list contains any of `compiler.own.cap`, `compiler.own.init`, or `compiler.own.unsafe_ck`, any missing dependency from `("compiler.types.layout", "compiler.types.check.reflect")` (in that topological order) is inserted right before the first trigger module.
- Preserved T443 duplicate-module rejection before auto-expansion and avoided duplicating `compiler.types.layout` / `compiler.types.check.reflect` when already present directly or via `compiler.types.typeck` expansion.
- Added check 12 in `tests/selfhost/bundle_common_selftest.py` covering both auto-inclusion (`compiler.own.cap`) and non-duplication when already explicitly present (`compiler.own.unsafe`). Updated `tests/selfhost/bundle_common_selftest.test` expected count from `11` to `12`.
- All 3 modified files preserve LF line endings (0 CRLF).

## Verification
- `python tests/selfhost/bundle_common_selftest.py`: PASS (`12 checks passed`, `merge selftest: 11 checks passed`)
- `python tests/selfhost/bundle_common_selftest_qa.py`: PASS (`8 checks passed`)
- `python .claude/skills/axiom-tasks/scripts/taskctl.py snapshot T558t`: PASS (`47 generator(s), 163 file(s), 84.3s`)
- `axtest.py --compiler build/axiomc2.exe -j 2 --no-cache` in `build-snap-T558t/` (with cached HEAD `axiomc2_O1_fe75b48adb9db574.exe`): `TOTAL 16 PASS 16 FAIL 0 SKIP 0 XFAIL 0` (5m54s)
  - `selfhost/bundle_common_selftest.test`
  - `selfhost/bundle_common_selftest_qa.test`
  - `opt/optir_verify_bounds/optir_verify_bounds.test`
  - `opt/optir_verify_bounds/qa_verify_bounds_extra.test`
  - `opt/optir_verify_bounds/strict_probe_lto.test`
  - `opt/optir_verify_bounds/strict_probe_passmgr.test`
  - `opt/optir_verify_bounds/strict_probe_pgo_gc.test`
  - `run/opt_alias/opt_alias_engine.test`
  - `run/opt_escape/opt_escape_engine.test`
  - `run/opt_loop_vec/opt_loop_vec_engine.test`
  - `run/opt_lto/opt_lto_engine.test`
  - `run/opt_passmgr/passmgr_verify_each.test`
  - `run/opt_pgo_gc/opt_pgo_gc_engine.test`
  - `run/opt_scalar/opt_scalar_engine.test`
  - `run/opt_slp_vec/opt_slp_vec_engine.test`
  - `run/perf_contract/perf_contract_engine.test`
- `python tools/ci_hosted.py --check`: PASS (`CI-HOSTED CHECK OK`)
- `python tools/archcheck.py`: PASS (`292 files scanned, 0 violations`)
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: PASS (`HARNESS OK`)

## Files changed
- tests/selfhost/bundle_common.py
- tests/selfhost/bundle_common_selftest.py
- tests/selfhost/bundle_common_selftest.test

STATUS: COMPLETE round=0
