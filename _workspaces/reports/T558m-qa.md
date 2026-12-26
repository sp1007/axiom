# T558m QA Report

## Round 0

### Checks performed & evidence
1. **Change-scope & harness checks (from repo root):**
   - `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T558m`: exit 0, 0 `REFUSED` lines (18 staged paths matching `T558m-report.md` before QA additions).
   - `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`.
2. **Original repros & valid counterpart (in `build-snap-T558m/` with `build/axiomc2.exe`):**
   - `_workspaces/parked/arch-findings-1225/g2_gend_read.ax`: exit 1, `AX_CONC_ESCAPING_VIEW` naming `w` at caller (`g2_gend_read.ax:15:48`).
   - `_workspaces/parked/arch-findings-1225/g2_gen_let.ax`: exit 1, `AX_CONC_ESCAPING_VIEW` naming `w` at caller (`g2_gen_let.ax:15:48`).
   - `_workspaces/parked/arch-findings-1225/g2_gen_mut.ax`: exit 1, `AX_CONC_ESCAPING_VIEW` naming `w` at caller (`g2_gen_mut.ax:15:48`).
   - `_workspaces/parked/arch-findings-1225/g6_let_inner.ax`: exit 1, `AX_CONC_ESCAPING_VIEW` naming `w` (`g6_let_inner.ax:17:28`).
   - `_workspaces/parked/arch-findings-1225/g6_mut_inner.ax`: exit 1, `AX_CONC_ESCAPING_VIEW` naming `w` (`g6_mut_inner.ax:17:28`).
   - `build-snap-T558m/tests/run/closure_capture/qa_drop_starts_thread.ax`: exit 0 (valid owning closure).
3. **Full `taskgate.py` (inside `build-snap-T558m/`, before adding QA failing tests):**
   - Command: `python tools/taskgate.py --task T558m --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal --cache-dir "../_workspaces/artifacts/compiler-cache" -j 2 --json-out "../_workspaces/artifacts/taskgate-T558m.json"`
   - Result: `TASKGATE T558m exit=0`
   - Planned: 233 ids (own 16, affected 196, smoke 37; deduplicated), 8 under `selfhost/`; unmatched changed files: none.
   - `axtest`: `TOTAL 328 PASS 328 FAIL 0 SKIP 0 XFAIL 0` (exit 0); `WEAK-NATIVE: 30 in the run; 0 in the task's own/changed tests`; `BASELINE OK`.
   - `archcheck`: `292 files scanned, 0 violations` (exit 0).
   - `memgate` (`corpus small`, milestone M2): `MEMGATE PASS (5 workload(s))`:
     - `b1_hello_O0`: arenas 0.13 MiB (+1.7%), heap_peak 0.85 MiB (+0.1%), rss 10.9 MB (-5.2%) — PASS
     - `b1_hello_O1`: arenas 0.13 MiB (+1.7%), heap_peak 0.85 MiB (+0.1%), rss 11.1 MB (-5.1%) — PASS
     - `b2_json_fmt_O1`: arenas 13.28 MiB (-0.4%), heap_peak 24.69 MiB (+0.5%), rss 37.6 MB (-2.6%) — PASS
     - `b3_intrinsic_ops_O1`: arenas 17.63 MiB (+0.2%), heap_peak 45.85 MiB (+0.2%), rss 58.0 MB (-1.7%) — PASS
     - `b4_gen_large_O1`: arenas 8.34 MiB (+1.5%), heap_peak 27.40 MiB (+1.7%), rss 52.1 MB (-13.6%) — PASS
4. **Native-evidence spot-proof (step 4a):**
   - Mutated `tests/run/thread_capture_escape/channel_move_ok.ax` in `build-snap-T558m/` (`stdout: d7 got=14 end` -> `stdout: d7 got=999 end`), ran `python tools/axtest.py --compiler build/axiomc2.exe --no-cache --filter channel_move_ok --verbose` -> `FAIL` in all 3 modes (`interp`, `native`, `native-O1`, `TOTAL 3 PASS 0 FAIL 3`), then restored the file.
   - All 3 run tests under `tests/run/thread_capture_escape/` have exact `stdout:` and `exit: 0`.

### Findings (5 soundness FAILs)

All 5 findings below are **safe-code use-after-free holes** accepted (`exit 0`) by `build-snap-T558m/build/axiomc2.exe check`. Each has a minimal UI regression test added under `tests/ui/thread_capture_escape/`.

#### Finding 1 — Trait-level generic type parameter escaping through a generic `T: Trait<F>` bound
- **Location:** `compiler/own/unsafe.ax:8228-8257` (`esc_fn_mask` trait-impl aggregation)
- **Expected:** `AX_CONC_ESCAPING_VIEW` at `run(S {}, || -> i32 { w.x })` naming `w`.
- **Actual:** Accepted (`exit 0`).
- **Root cause:** When mapping an impl method's escape mask `im` back to the trait method's type parameters, `esc_fn_mask` only checks `self_params` (mapping to `ESC_SELF_BIT`) and then loops `b` from `imp_p_n` to `29` (method-level type params). Impl-level type parameters (`b < imp_p_n`) that appear in the trait's type arguments (`impl<F> Launcher<F> for S`, where `F` is bit 0 and maps to trait param 0) are completely dropped, so `esc_fn_mask(Launcher.launch)` returns `0`.
- **Repro:** `tests/ui/thread_capture_escape/qa_trait_param_escape_err.ax`

#### Finding 2 — Mutual recursion in `esc_fn_mask` permanently caches `0 | ESC_DONE_BIT`
- **Location:** `compiler/own/unsafe.ax:8203-8267` (`esc_fn_mask`)
- **Expected:** `AX_CONC_ESCAPING_VIEW` at `a(|| -> i32 { w.x }, 0)` naming `w`.
- **Actual:** Accepted (`exit 0`).
- **Root cause:** When `b` calls `a` before calling `spawn(f)`, and `a` calls `b`, if `b` is analyzed first (`prime()` calls `b` before `bad()` calls `a`), `esc_fn_mask(b)` marks `b` `ESC_IN_PROGRESS_BIT` and recurses into `esc_fn_mask(a)`. `esc_fn_mask(a)` sees `b` is `IN_PROGRESS`, gets `0`, and **permanently caches `0 | ESC_DONE_BIT`** for `a`. `b` then discovers `spawn(f)` and caches `1 | ESC_DONE_BIT`, leaving `a` permanently poisoned as non-escaping.
- **Fix hint:** Track whether a cycle/in-progress back-edge was encountered (or iterate SCCs to a fixed point); do not commit `ESC_DONE_BIT` while dependent on an active in-progress ancestor.
- **Repro:** `tests/ui/thread_capture_escape/qa_mutual_rec_escape_err.ax`

#### Finding 3 — Passing `std.thread.spawn` (or other direct sinks) as a function value to a higher-order generic function
- **Location:** `compiler/own/unsafe.ax:8187-8268` (`esc_fn_mask`) and `compiler/own/unsafe.ax:8316-8346` (`esc_check_use_mode`)
- **Expected:** `AX_CONC_ESCAPING_VIEW` at `indirect(spawn, || -> i32 { w.x })` naming `w`.
- **Actual:** Accepted (`exit 0`).
- **Root cause:** `indirect(go, || w.x)` is caught because `esc_fn_mask(go)` sees the call to `spawn` inside `go`'s body and returns `1`. However, `std.thread.spawn` itself is a direct sink whose body calls a low-level runtime primitive rather than another sink in `esc_classify_sink_call`, so `esc_fn_mask(std.thread.spawn)` returns `0`. When `spawn` is used as a `HIR_EXPR_PATH` function value (not directly as a call callee), `esc_check_use` queries `esc_fn_mask(spawn)` -> `0` and misses it. (Same applies to other direct sinks such as `Builder.spawn`, `Sender.send`, `Executor.spawn`, etc. if used as function values.)
- **Repro:** `tests/ui/thread_capture_escape/qa_indirect_spawn_fnval_err.ax`

#### Finding 4 — `Drop` impl on an `enum` dropped as a temporary expression, via a generic `my_drop(...)`, or returned from a helper function
- **Location:** `compiler/own/unsafe.ax:5139,5229,8149` (`unsafe_check_expr` / `esc_scan_expr`)
- **Expected:** `AX_CONC_ESCAPING_VIEW` on `LaterE.Armed(|| w.x);`, `my_drop(LaterE.Armed(|| w.x));`, and `make_later_e(|| w.x);`.
- **Actual:** All three accepted (`exit 0`)! (Note: `let _g = LaterE.Armed(|| w.x);` IS rejected because `esc_check_drop_let` checks `let` bindings, confirming `LaterE`'s `Drop` impl is recognized.)
- **Root cause:** `esc_check_drop_expr` is only called on `HIR_EXPR_STRUCT` (line 5229), and `esc_scan_expr` only calls `esc_type_drop_params` on `HIR_EXPR_STRUCT` (line 8149) and `HIR_STMT_LET` (line 8171). Enum variant constructors (`LaterE.Armed(...)`) are `HIR_EXPR_CALL` (or `HIR_EXPR_PATH` for unit variants), so when an enum `Drop` guard is constructed and dropped as a temporary expression, passed to a generic function like `my_drop`, or returned from `make_later_e`, neither `esc_check_drop_expr` nor `esc_type_drop_params` ever runs on the `HIR_EXPR_CALL`'s result type.
- **Repro:** `tests/ui/thread_capture_escape/qa_drop_enum_temp_err.ax`

#### Finding 5 — Inside `std.thread.scope`, inner local views wrapped in a tuple/struct or reassigned to a `mut` view binding escape into `s.spawn`
- **Location:** `compiler/own/unsafe.ax:7741-7780` (`esc_type_find_view_rec` with `scoped == true`)
- **Expected:** `AX_CONC_ESCAPING_VIEW` on all three cases (`bad_tuple`, `bad_struct`, `bad_reassign`).
- **Actual:** All three accepted (`exit 0`).
- **Root cause:**
  1. At `compiler/own/unsafe.ax:7741-7743`, `if k == TY_VIEW || k == TY_MUT_VIEW { return !scoped; }` unconditionally returns `false` when `scoped == true`! So any `view<W>` / `mut_view<W>` stored inside a tuple `(view(w), 1)`, struct `Holder { r: view(w) }`, `Option`, array, or `Box` and captured by `CAP_COPY` or `CAP_MOVE` inside `s.spawn(...)` bypasses the check completely. Per task scope: *"T558r relies on this check to be complete ('no error' means that a view may stay): what it cannot see through is refused, with the variable named."*
  2. For `let mut r = view(outer); r = view(w); s.spawn(|| r.x);`, `conc_lookup_bind` only records `r`'s initial binding (`outer`), never updating/invalidating `b.region` on `HIR_STMT_ASSIGN` (`r = view(w)`), so `esc_sym_is_scope_local(b.region.root_sym)` sees `outer` instead of `w` and accepts the UAF.
- **Repro:** `tests/ui/thread_capture_escape/qa_scope_compound_and_reassign_err.ax`

### Note (non-blocking false positive)
- **Nested `scope`:** `scope(|s1| { let mut w1 = mk(1); scope(|s2| { s2.spawn(|| { w1.x = 7; w1.x }); ... }) })` is currently rejected with `AX_CONC_ESCAPING_VIEW` on `w1` because `esc_scope_locals` is a single flat set across nested `scope` closures. While conservative rejection is sound, tracking per-scope nesting depth (or associating each local with its enclosing `Scope` parameter symbol) would allow valid outer-scope borrows into inner `s2.spawn` while still rejecting inner-scope borrows into outer `s1.spawn`.

## Round 1

### Checks performed & evidence
1. **Change-scope check (from repo root):**
   - `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T558m`: exit 0, 24 staged paths (including all 5 Round 0 `qa_*.ax` tests), 0 `REFUSED` lines.
2. **Round 0 findings verification (in `build-snap-T558m/` with `build/axiomc2.exe`):**
   - **Finding 1 (Trait-level generic params — `qa_trait_param_escape_err.ax`):** FIXED & PASS. Audited `esc_hir_type_params` and `esc_fn_mask` trait-impl aggregation (`compiler/own/unsafe.ax:8445-8577`); impl-level generic params referenced in `(*it).trait_path`'s generic arguments are mapped onto trait param bits `0..tr_p_n`.
   - **Finding 2 (Mutual recursion cycle caching — `qa_mutual_rec_escape_err.ax`):** FIXED & PASS. Audited `esc_fn_mask` (`compiler/own/unsafe.ax:8500-8615`); root iterates up to 4 times while keeping `mask | ESC_IN_PROGRESS_BIT` in cache, and non-root cycle-dependent nodes reset their cache entry to `0u32` rather than committing `ESC_DONE_BIT`. Guaranteed bounded termination; no compile-time regression.
   - **Finding 3 (Direct sink as function value — `qa_indirect_spawn_fnval_err.ax`):** FIXED & PASS. Audited `esc_def_sink_kind` and `esc_fn_direct_sink_mask` (`compiler/own/unsafe.ax:8379-8443`); direct sinks (`std.thread.spawn`, `Builder.spawn`, `Executor.spawn`, `LocalExecutor.spawn_local`, `TaskGroup.spawn`, `Fiber.spawn`, `FiberScheduler.spawn`, `Sender.send` / `UnboundedSender.send` / `AsyncSender.send`, `Scope.spawn`, `@lang("spawn")`) return their escaping parameter mask when queried via `esc_fn_mask`.
   - **Finding 4 (`Drop` impl on an `enum` — `qa_drop_enum_temp_err.ax`):** FIXED & PASS. Audited `unsafe_check_expr` and `esc_scan_expr`; `esc_check_drop_expr` and `esc_type_drop_params` now run on `HIR_EXPR_CALL`, `HIR_EXPR_METHOD_CALL`, `HIR_EXPR_TUPLE`, and `HIR_EXPR_ARRAY` in addition to `HIR_EXPR_STRUCT`.
   - **Finding 5 (Scoped compound views & reassigned `mut` views — `qa_scope_compound_and_reassign_err.ax`):** FIXED & PASS. Audited `esc_type_find_view_rec` (`compiler/own/unsafe.ax:7742-7890`) and `esc_record_scope_assign` (`compiler/own/unsafe.ax:7416-7455`); `TY_VIEW`/`TY_MUT_VIEW` reached inside compound containers (`tuple`, `struct`, `enum`, `array`, `Box`) are rejected in scoped mode, and assignments inside `scope` taint the LHS root symbol when the RHS is rooted in a scope-local, tainted symbol, or unknown-provenance view-bearing expression.
3. **Targeted `thread_capture_escape` suite (in `build-snap-T558m/`, `--no-cache`):**
   - `python tools/axtest.py --compiler build/axiomc2.exe --no-cache --filter thread_capture_escape --verbose`
   - `TOTAL 27 PASS 27 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0` (all 5 `qa_*.ax` tests pass; all 3 run tests pass in `interp`, `native`, `native-O1`).
4. **Original repros & valid counterpart (in `build-snap-T558m/` with `build/axiomc2.exe`):**
   - `_workspaces/parked/arch-findings-1225/g2_gend_read.ax`, `g2_gen_let.ax`, `g2_gen_mut.ax`, `g6_let_inner.ax`, `g6_mut_inner.ax`: all exit 1 with `AX_CONC_ESCAPING_VIEW` naming `w` at the caller.
   - `tests/run/closure_capture/qa_drop_starts_thread.ax`: exit 0.
5. **Full `taskgate.py` (inside `build-snap-T558m/`):**
   - Command: `python tools/taskgate.py --task T558m --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal --cache-dir "../_workspaces/artifacts/compiler-cache" -j 2 --json-out "../_workspaces/artifacts/taskgate-T558m.json"`
   - Result: `TASKGATE T558m exit=0`
   - Planned: 239 ids (own 21, affected 201, smoke 38; deduplicated), 8 under `selfhost/`; unmatched changed files: none.
   - `axtest`: `TOTAL 334 PASS 334 FAIL 0 SKIP 0 XFAIL 0` (exit 0); `WEAK-NATIVE: 30 in the run; 0 in the task's own/changed tests`; `BASELINE OK`; `Failing ids: none`.
   - `Cache`: `CACHED 248, miss 0, uncacheable 52, stored 0, dep_source exact, verification sample seed=966606148 n=20 of 187 hits, mismatch none, rejected {}, producer snapshot`.
   - `archcheck`: `292 files scanned, 0 violations` (exit 0).
   - `smoke-check (tests/smoke.list)`: OK; est. worst-case draw 90 s.
   - `memgate` (`tools/memgate.py`, corpus small, milestone M2): `MEMGATE PASS (5 workload(s))`:

| workload | arenas MiB (vs baseline) | heap_peak MiB | rss MB (vs baseline) | cap | status |
|---|---|---|---|---|---|
| b1_hello_O0 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.8 (-6.1 %) | rss_mb<=32 | PASS |
| b1_hello_O1 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 11.0 (-6.0 %) | rss_mb<=32 | PASS |
| b2_json_fmt_O1 | 13.28 (-0.4 %) | 24.69 (+0.5 %) | 37.5 (-2.8 %) | rss_mb<=64 | PASS |
| b3_intrinsic_ops_O1 | 17.63 (+0.2 %) | 45.85 (+0.2 %) | 57.9 (-1.9 %) | rss_mb<=128 | PASS |
| b4_gen_large_O1 | 8.34 (+1.5 %) | 27.40 (+1.7 %) | 51.9 (-13.9 %) | rss_mb<=192 | PASS |

### Findings
None.

## Files changed
- tests/ui/thread_capture_escape/qa_trait_param_escape_err.ax
- tests/ui/thread_capture_escape/qa_mutual_rec_escape_err.ax
- tests/ui/thread_capture_escape/qa_indirect_spawn_fnval_err.ax
- tests/ui/thread_capture_escape/qa_drop_enum_temp_err.ax
- tests/ui/thread_capture_escape/qa_scope_compound_and_reassign_err.ax

VERDICT: PASS round=1
