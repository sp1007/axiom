# T558t QA Report

## Round 0

- Task: `T558t` (E14.2 — Auto-include `compiler.types.layout` and `compiler.types.check.reflect` in bundles containing `compiler.own.{cap,init,unsafe}`)
- Snapshot: `build-snap-T558t/` (HEAD `864fe30b` + T558t's 3 changed files; `build/axiomc2.exe` 11,202,048 bytes, cached HEAD `895aae12`, no compiler sources changed)
- Report verified: `_workspaces/reports/T558t-report.md` (last line `STATUS: COMPLETE round=0`)

### 1. Change scope & hygiene
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T558t`: exit 0, no `REFUSED` lines. Staged set:
  - `_workspaces/reports/T558t-report.md`
  - `tests/selfhost/bundle_common.py`
  - `tests/selfhost/bundle_common_selftest.py`
  - `tests/selfhost/bundle_common_selftest.test`
- Zero overlap with `T558l`, `T651n`, or `T799d`.
- LF line endings check inside `build-snap-T558t/`:
  - `tests/selfhost/bundle_common.py`: 74,199 bytes, `CR=0`
  - `tests/selfhost/bundle_common_selftest.py`: 15,570 bytes, `CR=0`
  - `tests/selfhost/bundle_common_selftest.test`: 249 bytes, `CR=0`

### 2. Code review & selftests
- `tests/selfhost/bundle_common.py`: adds `OWN_REFLECT_TRIGGERS` (`compiler.own.cap`, `compiler.own.init`, `compiler.own.unsafe_ck`), `OWN_REFLECT_DEPS` (`compiler.types.layout`, `compiler.types.check.reflect`), and `_expand_own_reflect_deps(names, files)` called right after `_expand_split_submodules(names, files)` and after `find_duplicate_modules(...)`. T443 duplicate-module rejection is preserved.
- `python tests/selfhost/bundle_common_selftest.py` (in snapshot): exit 0 — `bundle_common selftest: 12 checks passed`, `bundle_common merge selftest: 11 checks passed`.
- `python tests/selfhost/bundle_common_selftest_qa.py` (in snapshot): exit 0 — `bundle_common qa selftest: 8 checks passed`.
- `python tools/ci_hosted.py --check` (in snapshot): exit 0 — `CI-HOSTED CHECK OK` (predicted wall time 47.3 min at `-j 2`, bound 60 min).
- `python tools/archcheck.py` (in snapshot): exit 0 — `archcheck: 292 files scanned, 0 violations`.
- `python .claude/skills/axiom-tasks/scripts/harness_check.py` (in snapshot): exit 0 — `HARNESS OK`.

### 3. Adversarial boundary checks (run in snapshot, no files added)
1. `compiler.own.cap`, `compiler.own.init`, `compiler.own.unsafe_ck` each insert `compiler.types.layout` then `compiler.types.check.reflect` once before the trigger: PASS.
2. Partial dependency (`compiler.types.layout` already present) adds only `compiler.types.check.reflect` in order: PASS.
3. Partial dependency (`compiler.types.check.reflect` already present) adds only `compiler.types.layout` without duplication: PASS.
4. Multiple triggers (`cap`, `init`, `unsafe`) insert the dependencies once before the first trigger: PASS.
5. `compiler.types.typeck` already present (expanded to `compiler.types.check.*`) does not duplicate `compiler.types.layout` or `compiler.types.check.reflect`: PASS.
6. `compiler.own.move` alone does not trigger auto-inclusion: PASS.
7. T443 duplicate rejection (`['compiler.own.cap', 'compiler.own.cap']`, `['compiler.own.unsafe', 'compiler.own.unsafe_ck']`) still raises `ValueError`: PASS.
8. `tests/selfhost/opt/gen_opt_tests.py:CORE_MODULES` assembles with `compiler.types.layout` and `compiler.types.check.reflect` exactly once: PASS.

### 4. All 14 previously red CI tests + 2 selftests
Command (in `build-snap-T558t/`):
`python tools/axtest.py --compiler build/axiomc2.exe -j 2 --cache-dir "D:\projects\compiler\new lang\_workspaces\artifacts\axtest-cache" --id-file scratch/t558t_ci_ids.txt`
- Result: exit 0 — `TOTAL 16 PASS 16 FAIL 0 SKIP 0 XFAIL 0` (7m21s; `CACHED 0 HITS 0 MISS 0 UNCACHEABLE 16 STORED 0 dep_source=exact`, `WEAK-NATIVE 0`).
- All 14 CI probe tests verified passing:
  - `opt/optir_verify_bounds/{optir_verify_bounds,qa_verify_bounds_extra,strict_probe_lto,strict_probe_passmgr,strict_probe_pgo_gc}.test`
  - `run/opt_alias/opt_alias_engine.test`
  - `run/opt_escape/opt_escape_engine.test`
  - `run/opt_loop_vec/opt_loop_vec_engine.test`
  - `run/opt_lto/opt_lto_engine.test`
  - `run/opt_passmgr/passmgr_verify_each.test`
  - `run/opt_pgo_gc/opt_pgo_gc_engine.test`
  - `run/opt_scalar/opt_scalar_engine.test`
  - `run/opt_slp_vec/opt_slp_vec_engine.test`
  - `run/perf_contract/perf_contract_engine.test`
- Plus `selfhost/bundle_common_selftest.test` and `selfhost/bundle_common_selftest_qa.test`.

### 5. Full `taskgate.py`
Command (in `build-snap-T558t/`):
`python tools/taskgate.py --task T558t --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal --cache-dir "D:\projects\compiler\new lang\_workspaces\artifacts\axtest-cache" -j 2 --json-out _workspaces/artifacts/taskgate-T558t.json`
- Planned: `145 ids (own 1, affected 109, smoke 37; deduplicated), 108 under selfhost/`
- Wall time: `4440.5s` (~1h14m)
- `axtest`: `TOTAL 275 PASS 272 FAIL 2 SKIP 1 XFAIL 0` (exit 1)
  - `CACHED 0 HITS 0 MISS 27 UNCACHEABLE 118 STORED 26 dep_source=exact`
  - `WEAK-NATIVE: 1 in the run; 0 in the task's own/changed tests`
- `archcheck`: exit 0 (`archcheck: 292 files scanned, 0 violations`)
- `smoke-check`: OK (`est. worst-case draw 80.5 s`)
- `memgate`: not run (`the change set touches neither compiler/ nor std/`)
- Failing id outside `_workspaces/baseline-failures.txt`:
  - `selfhost/obj_link_driver/qa_obj_link_driver_diff.ax` (`[native]` exit 113 in 195.5s, `[native-O1]` exit 113 in 154.3s)

### 6. Root-cause proof for `selfhost/obj_link_driver/qa_obj_link_driver_diff.ax` (new pre-existing failure at HEAD)
- Exit code `113` in `tests/selfhost/obj_link_driver/gen_obj_link_driver_tests.py` is `code = 100 + 10 * k` with `k = 1` (`tests/mc/isel/vs1_arith.ax`), check `+3`: `build_matches(1, emit_obj=true, opt_o1=true, stack_reserve=false, case_blob(1, 3))` (`-O1 --emit-obj` mismatch vs `axiom0` golden).
- `drv.FULL_MODULES + T085_MODULES` already contains both `compiler.types.layout` and `compiler.types.check.reflect` (105/105 modules identical before and after `_expand_own_reflect_deps`).
- Direct byte-identity proof comparing `HEAD:tests/selfhost/bundle_common.py` vs T558t's `tests/selfhost/bundle_common.py`:
  - `len_new: 10397577 sha256_new: 8d9270d1dd3b90e0a521110f663c86401919e2e5013f26d5167ea57f3b6e768b`
  - `len_head: 10397577 sha256_head: 8d9270d1dd3b90e0a521110f663c86401919e2e5013f26d5167ea57f3b6e768b`
  - `BYTE_IDENTICAL: True`
- Thus `qa_obj_link_driver_diff.ax` is byte-identical to HEAD and compiled with the exact same cached HEAD `axiomc2.exe` (`895aae12`). Per `axiom-qa.md`, this is a **new pre-existing failure at HEAD**, not caused by T558t.

### Follow-ups (for `axiom-architect`)
- **New pre-existing failure at HEAD:** `selfhost/obj_link_driver/qa_obj_link_driver_diff.ax` fails on both `[native]` and `[native-O1]` with exit `113` (`tests/mc/isel/vs1_arith.ax`, `-O1 --emit-obj` byte mismatch vs `axiom0` golden). Not in `_workspaces/baseline-failures.txt`; unrelated to T558t.

### Findings
- None against T558t.

VERDICT: PASS round=0
