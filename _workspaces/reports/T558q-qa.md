# T558q QA Report

## Round 0

### Checks performed (in `build-snap-T558q/`)
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T558q`: 37 files staged, 0 `REFUSED`.
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`.
- `python tools/archcheck.py`: `292 files scanned, 0 violations`.
- `python tools/memgate.py --corpus small --compiler build/axiomc2.exe`: `MEMGATE PASS (5 workload(s))`:

| workload | arenas MiB (vs baseline) | heap_peak MiB | rss MB (vs baseline) | cap | status |
|---|---|---|---|---|---|
| b1_hello_O0 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.7 (-7.0 %) | rss_mb<=32 | PASS |
| b1_hello_O1 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.9 (-6.8 %) | rss_mb<=32 | PASS |
| b2_json_fmt_O1 | 13.42 (+0.7 %) | 24.92 (+1.5 %) | 37.6 (-2.6 %) | rss_mb<=64 | PASS |
| b3_intrinsic_ops_O1 | 17.63 (+0.2 %) | 45.85 (+0.2 %) | 57.8 (-2.0 %) | rss_mb<=128 | PASS |
| b4_gen_large_O1 | 8.34 (+1.5 %) | 27.40 (+1.7 %) | 51.9 (-13.9 %) | rss_mb<=192 | PASS |

- `python tools/axtest.py --compiler build/axiomc2.exe --filter drop_uses_view --cache-dir "D:\projects\compiler\new lang\_workspaces\artifacts\axtest-cache" -j 2`: `TOTAL 43 PASS 43 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`).
- **Native mutation spot-proof** on `build-snap-T558q/tests/run/drop_uses_view/order.ax` (mutated `stdout:` `"end v1 d1 "` -> `"MUTATED v1 d1 "`, ran `python tools/axtest.py --compiler build/axiomc2.exe --filter run/drop_uses_view/order --no-cache -j 2`, then restored): `FAIL` in `interp`, `native`, and `native-O1` (`TOTAL 5 PASS 2 FAIL 3`, exit 1).
- **Direct stderr verification** of all 27 error tests in `tests/ui/drop_uses_view/*_err.ax` via `build-snap-T558q/build/axiomc2.exe check`: **27/27 MISMATCH** against their own `// stderr-contains:` expectations and the T558q spec message requirements (see Findings F1 and F2).
- **Adversarial audit** of `own_drop_reads_view` (`compiler/own/init.ax`) and `CapGuards` (`compiler/own/cap.ax`):
  - Cycle termination (`OwnSeenTypes`, cap 256 -> conservative `true`), `Copy`/`Send`/`Share` marker filtering (`def_dom != 1u8`), move-on-one-path, unwind-only path, assignment over guard (`let mut g = Vd { v: view(w) }; let z = w; g = Vd { v: view(u) };` rejected with `AX_CAP_OUTLIVES_OWNER`, and `g = Vd { v: view(u) }; let z = w;` accepted), and `TY_ENUM` (Axiom `compiler/mir/drop.ax` only calls user `Drop` on `TY_STRUCT`; verified `impl Drop for Ev` is not invoked at runtime) are all sound.
  - Full `taskgate.py` deferred to Round 1 because Findings F1 and F2 are blocking failures requiring a compiler fix and rebuild.

### Findings

1. **F1 — Dangling stack pointer `(*gs).str_in = address_of(*str_in)` causes ALL guard diagnostics to lose local names (wrong label and help text on 26/27 UI tests)**
   - **Location**: `compiler/own/cap.ax:3934` (`cap_guards_new`), read at `compiler/own/cap.ax:4471` (`capg_push_name`) and `compiler/own/cap.ax:4529` (`cap_guard_emit`).
   - **Cause**: `cap_guards_new(body: view<MirBody>, str_in: view<StrInterner>, unwinds: bool)` stores `(*gs).str_in = address_of(*str_in);`. Because `address_of` takes its argument by value, `*str_in` is copied to a stack temporary inside `cap_guards_new` and `(*gs).str_in` points into `cap_guards_new`'s dead stack frame after return (use-after-return UB). When `capg_push_name` later calls `interner_get(view(*str_in), StrId { v: nv })`, it reads corrupted memory and returns an empty `StrView`, causing `has_holder` and `has_owner` to be `false`.
   - **Expected** (per task Message & Acceptance, and `// stderr-contains:` in `tests/ui/drop_uses_view/move_let_err.ax`):
     - Label: `` `g` reads `w` when it is dropped ``
     - Help: ``drop `g` first: write `drop(g);` before this line``
   - **Actual**:
     - Label: `this value reads it when it is dropped`
     - Help: ``give the value that reads it a name with `let` and drop that first``
   - **Repro**:
     `build-snap-T558q\build\axiomc2.exe check build-snap-T558q\tests\ui\drop_uses_view\move_let_err.ax`
     (Same failure across all 26 non-`owner_declared_later` UI error tests in `tests/ui/drop_uses_view/`.)
   - **Fix hint**: Do not stash `address_of(*str_in)` inside `CapGuards` across function return. Pass `str_in` directly into `cap_guard_emit` (e.g. from `own_cap_check_impl`'s `str_in: *const StrInterner`, or pass `str_in: *const StrInterner` from the caller whose `StrInterner` outlives `guards`).

2. **F2 — `owner_declared_later_err.ax` emits NO label and NO help under `axiomc check` / `build` / `run`**
   - **Location**: `compiler/driver/pipeline.ax:4690` (calls `own_cap_check(view(*body), mut_view(ctx.sess.diag_sink))` with `guards = null`) vs `compiler/own/init.ax:1895` (`own_check` calls `own_cap_check_guarded` — only used by `inspect --emit=mir` via `compiler/own_mir_verify/session.ax:528`).
   - **Cause**: In the normal compiler driver (`check`, `build`, `run`), `pipeline.ax:4690` calls `own_cap_check` (which passes `guards = null`) before `own_check_init_only`. Because `owner_declared_later_err.ax` triggers `cap_store_outlives` during `own_cap_check`, `cap_emit_bind` sees `fctx.guards == null` and falls back to `emit_cap_diag` with 0 labels and 0 helps.
   - **Expected** (per task Message & Acceptance, and `// stderr-contains:` in `tests/ui/drop_uses_view/owner_declared_later_err.ax`):
     - Label: `` `o` reads `w` when it is dropped ``
     - Help: ``declare `w` before `o` ``
   - **Actual** (`axiomc2.exe check --json build-snap-T558q/tests/ui/drop_uses_view/owner_declared_later_err.ax`):
     - `"labels":[]`, `"helps":[]` (no label, no help at all).
   - **Repro**:
     `build-snap-T558q\build\axiomc2.exe check --json build-snap-T558q\tests\ui\drop_uses_view\owner_declared_later_err.ax`
   - **Fix hint**: Either have the orchestrator add `compiler/driver/pipeline.ax` to T558q's `locks:`/`paths:` so `pipeline.ax:4690` passes `guards` (via `own_cap_check_guarded` or `own_check`), or ensure `own_cap_check_guarded` is the path used by `check`/`build`.

### Follow-ups
- **`tools/axtest.py` (`run_ui`, lines 1070–1111)**: `test: ui` runs `check --json` and only validates `//~ ERROR` annotations; it silently ignores `// stderr-contains:` directives (which are only checked in `judge()` for `run`/`diff`/`exec` tests). That is why all 27 `tests/ui/drop_uses_view/*_err.ax` tests reported `PASS` in `axtest.py` despite failing every single `// stderr-contains:` directive. Recommend filing a tooling follow-up so `run_ui` checks `stderr-contains:` (against rendered text or JSON labels/helps) or rejects unsupported directives on `test: ui`.

### Files changed
none

VERDICT: FAIL round=0

## Round 1

### Verification of Round 0 findings
- **F1 (RESOLVED)**: Removed dangling `str_in: *const StrInterner` (`address_of(*str_in)`) from `CapGuards`; `str_in` is now passed directly into `own_cap_check_guarded` -> `own_cap_check_impl` -> `cap_guard_emit` / `capg_push_name`. Also added `pipe_fill_mir_local_names` and `pipe_fill_async_hir_pat_names` in `compiler/driver/pipeline.ax` so `MIR_LOCAL_USER` bindings (including `async fn` and `let mut`) recover their identifier names from declaration spans.
- **F2 (RESOLVED)**: `pipeline_stage_own` in `compiler/driver/pipeline.ax` now builds `guards` via `own_guards_build`, calls `own_cap_check_guarded`, and frees `guards` with `cap_guards_free`.
- **Direct stderr & `--json` verification across all 27 `tests/ui/drop_uses_view/*_err.ax`** via `build-snap-T558q/build/axiomc2.exe check` (and `check --json`): **27/27 matched, 0 mismatches**. Representative outputs verified verbatim:
  - `move_let_err.ax`: `AX_CAP_OUTLIVES_OWNER`, label `` `g` reads `w` when it is dropped ``, help ``drop `g` first: write `drop(g);` before this line``
  - `owner_declared_later_err.ax`: `AX_CAP_OUTLIVES_OWNER`, label `` `o` reads `w` when it is dropped ``, help ``declare `w` before `o` ``
  - `async_fn_err.ax`: `AX_CAP_OUTLIVES_OWNER`, label `` `g` reads `w` when it is dropped ``, help ``drop `g` first: write `drop(g);` before this line``
  - `unwind_only_err.ax` (`--panic unwind`): `AX_CAP_OUTLIVES_OWNER`, label `` `g` reads `w` when it is dropped ``, help ``drop `g` first: write `drop(g);` before this line``

### Checks performed (in `build-snap-T558q/`)
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T558q`: 39 files staged (37 task files + 2 reports), 0 `REFUSED`.
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`.
- `python tools/archcheck.py`: `292 files scanned, 0 violations`.
- `python tools/build_axiomc.py --stage 3 --out build`: `FIXED-POINT (O1) OK`: `sha256(axiomc2_O1) == sha256(axiomc3_O1) == cb1c29b2be23422986476e35cc63bc89b3c2cc6cf81e37acec063772fb63e819` (`11096576` bytes; Stage 1 `e80f69b35e63f9db` and Stage 2/3 reused with verified inputs hash `045f8443e2c1a2b2`, matching Round 1's `STAGE0-GUARD OK` build; `BUILD-AXIOMC OK`).
- **Native mutation spot-proof** on `build-snap-T558q/tests/run/drop_uses_view/order.ax` (mutated `// stdout: end v1 d1 ` -> `// stdout: MUTATED v1 d1 `, ran `python tools/axtest.py --compiler build/axiomc2.exe --filter run/drop_uses_view/order --no-cache -j 2`, then restored): `FAIL` in `interp`, `native`, and `native-O1` (`TOTAL 5 PASS 2 FAIL 3`, exit 1).
- **Full `taskgate.py`** (`python tools/taskgate.py --task T558q --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal --cache-dir "D:\projects\compiler\new lang\_workspaces\artifacts\axtest-cache" -j 2 --json-out _workspaces/artifacts/taskgate-T558q.json`):
  - Planned: `340 ids` (own `34`, affected `305`, smoke `38`; deduplicated), `16` under `selfhost/`, `0` unmatched, `13` deferred to periodic full run.
  - Smoke: `seed=1661132991` (always `run/str/hello.ax`, `ui/typeck/type_unknown.ax`, `diff/002-arithmetic.ax` + 35 group picks).
  - Cache: `CACHED 0, miss 261, uncacheable 79, stored 244, dep_source exact, mismatch none`.
  - `WEAK-NATIVE: 30 in the run; 0 in the task's own/changed tests`.
  - `Baseline: BASELINE OK`, `Failing ids: none`.
  - `archcheck: clean (exit 0) archcheck: 292 files scanned, 0 violations`.
  - `smoke-check (tests/smoke.list): OK; est. worst-case draw 87 s`.
  - `axtest: TOTAL 504 PASS 504 FAIL 0 SKIP 0 XFAIL 0 (exit 0)`.
  - `TASKGATE T558q exit=0` (duration 10m41s).

### memgate (`tools/memgate.py`, corpus small, milestone M2)

| workload | arenas MiB (vs baseline) | heap_peak MiB | rss MB (vs baseline) | cap | status |
|---|---|---|---|---|---|
| b1_hello_O0 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.7 (-7.0 %) | rss_mb<=32 | PASS |
| b1_hello_O1 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.9 (-6.8 %) | rss_mb<=32 | PASS |
| b2_json_fmt_O1 | 13.28 (-0.4 %) | 24.69 (+0.5 %) | 37.5 (-2.8 %) | rss_mb<=64 | PASS |
| b3_intrinsic_ops_O1 | 17.63 (+0.2 %) | 45.85 (+0.2 %) | 58.0 (-1.7 %) | rss_mb<=128 | PASS |
| b4_gen_large_O1 | 8.34 (+1.5 %) | 27.40 (+1.7 %) | 52.0 (-13.8 %) | rss_mb<=192 | PASS |

MEMGATE PASS (5 workload(s))

### Findings
none

### Follow-ups
- (Carried from Round 0) `tools/axtest.py` `run_ui` silently ignores `// stderr-contains:` directives on `test: ui` tests; consider checking them or rejecting unsupported directives on `test: ui`.

VERDICT: PASS round=1
