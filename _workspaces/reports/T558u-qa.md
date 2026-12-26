# T558u QA Report

## Round 0

### Gate Scope & Environment
- Snapshot: `build-snap-T558u/` (HEAD `3cfc004` + T558u's 3 files, bundles regenerated).
- Compiler under test: `build-snap-T558u/build/axiomc2.exe`.
- Main working tree untouched.

### Checks Performed & Evidence

1. **Task change audit (`python .claude/skills/axiom-tasks/scripts/taskctl.py changes T558u`):**
   - `stage _workspaces/reports/T558u-report.md`
   - `stage compiler/own/init.ax`
   - `stage tests/ui/linux_target/linux_target.py`
   - Zero `REFUSED` lines. Report ends with `STATUS: COMPLETE round=0`.

2. **Code review — `compiler/own/init.ax` (`rv_type_has_mut_view_container_vis`, lines 3142–3161):**
   - `id_v` is entered into `vis` at line 3056 before entering the `TY_CLOSURE` branch.
   - `let saved_len = vis.len;` saves the stack depth including `id_v` and all outer ancestors.
   - After the capture loop sets `has_cap_dst = true`, `while vis.len > saved_len { small_u32_pop(mut_view(*vis)); }` restores `vis.len` strictly to `saved_len`, popping only entries pushed during the capture check.
   - Outer-ancestor cycle protection (`vis[0..saved_len]`) remains intact so recursive closure/struct types terminate without infinite recursion.
   - No fixed-depth cutoff is reintroduced.
   - `small_u32_pop` (`compiler/types/types.ax:4922`) correctly decrements `l.len` when `l.len > 0`.

3. **Code review — `tests/ui/linux_target/linux_target.py`:**
   - Verified via `git -C build-snap-T558u diff`: removed **only** the 6 entries legitimately enabled by `T651j` (`9c05e2a3`):
     - `thread_local_static`
     - `thread_intrinsic`
     - `thread_through_std`
     - `thread_in_static_table`
     - `thread_std_in_static_table`
     - `thread_in_repeat`
   - Cross-checked against `git show 9c05e2a3 -- compiler/driver/target_linux.ax` (removed `is_tls` rejection, `MIR_LOCAL_TLS` scan edge, and `thread_`/`futex_` entries in `lx_intrinsic_feature`).
   - All remaining `AXS-ELFS-058` rejections remain intact (`fiber_intrinsic`, `aio_intrinsic`, `link_declaration`, `foreign_function`, `hosted_at`, `at_binding`, `foreign_in_static_table`, `stack_protector`, `hardened`, `missing_upper_case_input`, `versioned_library`, `object_input`, `library_name`, `panic_unwind`, `kind_object`, `kind_library`, `kind_dll`).

4. **Fixed-point binary hash check (in `build-snap-T558u/build/`):**
   - `axiomc2_O1.exe == axiomc3_O1.exe`: `True` (`b5c51d58d85dff6953aecafb048822e993549b61cc2318f6b93f74720abe7963`, 11340800 bytes)
   - `axiomc.exe == axiomc2.exe`: `True` (`b5c51d58d85dff6953aecafb048822e993549b61cc2318f6b93f74720abe7963`)

5. **`archcheck` & `harness_check.py`:**
   - `Set-Location 'build-snap-T558u'; python tools/archcheck.py` → `archcheck: 293 files scanned, 0 violations` (exit 0)
   - `python .claude/skills/axiom-tasks/scripts/harness_check.py` → `HARNESS OK` (exit 0; 1 pre-existing optional hook WARN)

6. **Full `taskgate.py` (run once in `build-snap-T558u/`):**
   - Command: `python tools/taskgate.py --task T558u --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --cache-dir "D:\projects\compiler\new lang\_workspaces\artifacts\compiler-cache" --json-out "D:\projects\compiler\new lang\_workspaces\artifacts\taskgate-T558u.json"`
   - Result: `TASKGATE T558u exit=0`
   - `axtest: TOTAL 327 PASS 327 FAIL 0 SKIP 0 XFAIL 0` (exit 0)
   - `Cache: CACHED 0, miss 207, uncacheable 35, stored 194, dep_source exact, mismatch none, producer snapshot`
   - `WEAK-NATIVE: 31 in the run; 0 in the task's own/changed tests`
   - `Baseline: BASELINE OK`, `Failing ids: none`
   - `archcheck: clean (exit 0) archcheck: 293 files scanned, 0 violations`
   - `smoke-check (tests/smoke.list): OK; est. worst-case draw 86 s`
   - Specific required tests confirmed PASS:
     - `ui/cap_store_via_mut_view/*` (22/22 PASS), including `ho_closure_ret_mut_view_outlives.ax` and `qa_t514r_ho_closure_tuple_mut_view_ret_outlives.ax`
     - `ui/linux_target/linux_target.test` PASS
     - `ui/linux_target/qa_refused.test` PASS

   ### memgate (`tools/memgate.py`, corpus small, milestone M2)

   | workload | arenas MiB (vs baseline) | heap_peak MiB | rss MB (vs baseline) | cap | status |
   |---|---|---|---|---|---|
   | b1_hello_O0 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.8 (-6.1 %) | rss_mb<=32 | PASS |
   | b1_hello_O1 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 11.0 (-6.0 %) | rss_mb<=32 | PASS |
   | b2_json_fmt_O1 | 13.31 (-0.2 %) | 24.75 (+0.8 %) | 37.7 (-2.3 %) | rss_mb<=64 | PASS |
   | b3_intrinsic_ops_O1 | 17.63 (+0.2 %) | 45.85 (+0.2 %) | 58.0 (-1.7 %) | rss_mb<=128 | PASS |
   | b4_gen_large_O1 | 8.34 (+1.5 %) | 27.40 (+1.7 %) | 52.0 (-13.8 %) | rss_mb<=192 | PASS |

   `MEMGATE PASS (5 workload(s))`

7. **`checker_limits` verification (not in `taskgate.py` automatic affected set):**
   - Command: `Set-Location 'build-snap-T558u'; python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --cache-dir "D:\projects\compiler\new lang\_workspaces\artifacts\compiler-cache" --filter checker_limits`
   - Result: `TOTAL 22 PASS 22 FAIL 0 SKIP 0 XFAIL 0` (exit 0; covers both `ui/checker_limits` and `run/checker_limits`).

### Findings
- None.

### Files changed
(None added by QA.)

VERDICT: PASS round=0
