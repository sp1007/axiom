# T558n QA Report — E14.2: No Silent Fixed Limits in the Safety Checks

## Round 0

### Summary
The core elimination of silent fixed limits across `compiler/own`, `compiler/types`, `compiler/traits`, `compiler/mir`, `compiler/lir`, and `compiler/interp_opt/session.ax` is solid: all 4 headline repros (`send40.ax`, `gen257.ax`, `genyield130.ax`, `deep20.ax`), all 10 engineer-added regression tests, `SmallU32List`/`SmallUsizeList` memory-safety checks, `archcheck`, `harness_check`, `memgate`, and all 1,464 other tests in the 917-ID `taskgate` run passed.

However, adversarial testing of recursive types through a generic `Send` wrapper (Task Scope: *"For recursion over types use a visited set; a recursive type through `Box` or a pointer must still end"*) uncovered a **compiler stack overflow (`STATUS_STACK_OVERFLOW`, exit `-1073741571`)** introduced in `compiler/traits/solver.ax:3307,3312`.

---

### Findings

#### Finding 1 (FAIL — Compiler stack overflow on recursive type through generic `Send` wrapper)
- **Location:** `compiler/traits/solver.ax:3307` and `compiler/traits/solver.ax:3312` (`type_satisfies_auto_trait_vis`)
- **Root cause:** When converting `type_satisfies_auto_trait` to `type_satisfies_auto_trait_vis` with a `SmallU32List` visited set, the calls to `impl_bounds_satisfied` were changed from `depth + 1` to hardcoded `1`, and `vis` is not threaded through `impl_bounds_satisfied` -> `satisfies_bound_depth` -> `type_satisfies_auto_trait`:
  ```axiom
  if unsafe { (*it).is_negative } {
      if impl_bounds_satisfied(hir, thir, it, (TypeId { v: arg_v }), str_in, db, 1) {
          return false;
      }
  } else {
      saw_positive_impl = true;
      if impl_bounds_satisfied(hir, thir, it, (TypeId { v: arg_v }), str_in, db, 1) {
          return true;
      }
  }
  ```
  For a recursive type through a generic `Send` wrapper (`struct MyBox<T> { p: *mut T }; unsafe impl<T: Send> Send for MyBox<T> {}; struct Node { val: i32, next: Option<MyBox<Node>> }`):
  1. `type_satisfies_auto_trait(Node, Send)` creates `vis = {Node}` and recurses into `Option<MyBox<Node>>` -> `MyBox<Node>`.
  2. `MyBox<Node>` matches `unsafe impl<T: Send> Send for MyBox<T> {}` and calls `impl_bounds_satisfied(..., 1)`.
  3. `impl_bounds_satisfied` calls `satisfies_bound_depth(Node, Send, 2)` -> `type_satisfies_auto_trait(Node, Send, 2)`, which allocates a **brand new empty `vis`** and recurses back into `impl_bounds_satisfied(..., 1)`, resetting `depth` to `1` on every cycle.
  4. Result: **unconditional infinite recursion**, hanging for ~31s and crashing with `STATUS_STACK_OVERFLOW` (`-1073741571` / `0xC00000FD`).
- **Expected:** `Node` is coinductively `Send`; compilation terminates cleanly and runs with stdout `42` (interp, native, native-O1).
- **Actual:** `build-snap-T558n/build/axiomc2.exe check tests/run/checker_limits/send_recursive_generic_box_ok.ax` exits with `-1073741571` after 31s; in `taskgate` (`axtest`), `run/checker_limits/send_recursive_generic_box_ok.ax` times out in all 3 legs (`interp`, `native`, `native-O1`) and also causes `link/dll/gnu_ld_run.test` to fail (`1/1712 GNU ld cross-linked tests failed: checker_limits/send_recursive_generic_box_ok.ax`).
- **Repro:** Added as adversarial regression test `tests/run/checker_limits/send_recursive_generic_box_ok.ax`.
- **Suggested fix:** Thread `vis: mut_view<SmallU32List>` (or an optional visited-set pointer/helper) through `impl_bounds_satisfied` and `satisfies_bound_depth` so `type_satisfies_auto_trait_vis` reuses the active coinductive visited set when checking impl bounds, and pass `depth + 1` (never hardcoded `1`) to `impl_bounds_satisfied`.

#### Note 1 (Minor — Report Audit Table Completeness)
- The Scope grep also matched `compiler/mir/mir.ax:3733` (`if op_count < 32 {`) and `compiler/mir/mir.ax:4587` (`if scount < 32 {`). Both are in the MIR text parser (`mp_parse_rvalue` / `mp_parse_terminator`), not safety checks (harmless), but were omitted from the In-Scope Audit Table in `_workspaces/reports/T558n-report.md`. Please add those two entries to the report table in Round 1 so Acceptance #3 ("After the change the grep of the Scope gives only places that are listed in the report with a reason") is strictly satisfied.

---

### Checks Performed & Evidence

1. **`taskctl.py changes T558n` & `harness_check.py`**:
   - `taskctl.py changes T558n`: 0 `REFUSED` lines (35 files staged incl. QA-added tests).
   - `python .claude/skills/axiom-tasks/scripts/harness_check.py` (in `build-snap-T558n/`): `HARNESS OK`.
   - Fixed-point binary verification: `sha256(build/axiomc2.exe) == sha256(build/axiomc3.exe) == 19376B5BB8771F3AFD77B1FF888FD057AC49F8EE3430094CF120F53840B053AF`.

2. **Scope Grep Audit** (`&& .* < (8|15|16|31|32|63|64|127|128|255|256)|if .* < (32|64|128|256) {|depth(_v)? (>|>=) [0-9]+` across `compiler/own`, `compiler/types`, `compiler/traits`, `compiler/mir`, `compiler/lir`, `compiler/interp_opt/session.ax`):
   - Verified all remaining matches:
     - `compiler/own/unsafe.ax` (16 matches in `copy_req_*`): conservative `Copy`-bound solver (fails closed with `COPY_GOAL_UNKNOWN`/`false`).
     - `compiler/types/typeck.ax` (4 matches): integer bit-width (`< 128u64`) and literal digit checks (`< 8`, `< 16`).
     - `compiler/types/check/items.ax:3864`, `compiler/traits/solver.ax:2621`, `compiler/mir/builder.ax:2719,9680`: `> 0` nesting checks.
     - `compiler/types/check/profiles.ax:1656`, `compiler/types/check/unsafe_check.ax:1754`: diagnostic call-chain display limit (`hops < 16`).
     - `compiler/traits/solver.ax:3508,3777`, `compiler/mir/builder.ax:882`, `compiler/lir/builder.ax:2792`: raised to `depth > 256` with safe fallback (`false` / `0u8` / `LIR_VREG_NONE`).
     - `compiler/mir/builder.ax:1841,1873,7468,9972`: enum variant index `< 256u32`; `13392` and `compiler/lir/builder.ax:6554`: register class `16..31` (XMM); `compiler/mir/mir.ax:1882,2603,3368`: ASCII printable / hex-digit checks; `compiler/lir/vec_lower/mod.ax:1153`: vector width `< 256u16`; `compiler/interp_opt/session.ax:987`: comptime call-depth limit.
     - `compiler/mir/mir.ax:3733,4587`: MIR text parser (`op_count < 32`, `scount < 32`) — harmless, noted in Note 1.
   - Additional broader grep (`depth/hops/rounds` `<` / `<=` / `>` / `>=`) verified `compiler/own/cap.ax:2345,2663` (`FastCapCtx` `depth < 16`) by testing 18-, 20-, and 40-deep reborrow chains through calls with all intermediate views reassigned (`AX_CAP_CONFLICT_MUT` still reported on `x = 2`).

3. **Headline Repros (`_workspaces/parked/arch-findings-1225/`)** against `build-snap-T558n/build/axiomc2.exe`:
   - `send40.ax`: `check` exit 1, `error[AX_CONC_CAPTURE_NOT_SEND]` at line 45:10.
   - `gen257.ax`: `check` exit 1, `error[AX_CONC_CAPTURE_NOT_SEND]` at line 523:13.
   - `genyield130.ax`: `check` exit 1, `error[AX_GEN_SELF_BORROW_ACROSS_YIELD]` at line 137:5.
   - `deep20.ax`: `run --interp` and `run` (native) both exit 0 with exact stdout `d500 500d0 d1 d2 d3 d4 d5 d6 d7 d8 d9 d10 d11 d12 d13 d14 d15 d16 d17 d18 d19 `.

4. **Memory Safety Audit of `SmallU32List` / `SmallUsizeList` (`compiler/types/types.ax`)**:
   - Audited `init`, `grow`, `get`, `set`, `push`, `pop`, `contains`, `enter`, `free` for both types: exact size/alignment match between `heap_alloc` and `heap_free`, clean inline-to-heap spill without UAF or double-free.
   - Verified `free >= init` across all 16 files using `small_u32_init`/`small_usize_init`.

5. **Native-Evidence Spot-Proof (Step 4a)**:
   - Mutated `tests/run/checker_limits/drop_deep20.ax` in `build-snap-T558n/` only (`d19 ` -> `d19_WRONG `), ran `python tools/axtest.py --compiler build/axiomc2.exe --no-cache -j 2 run/checker_limits/drop_deep20.ax`:
     `FAIL run/checker_limits/drop_deep20.ax [interp]`, `FAIL [native]`, `FAIL [native-O1]` (`TOTAL 3 PASS 0 FAIL 3`, `WEAK-NATIVE 0`), then restored the file.

6. **Adversarial Tests Added**:
   - `tests/run/checker_limits/drop_recursive_box_ok.ax`: recursive `DropNode` through `std.alloc.box.Box` with `impl Drop` — PASS in `interp`, `native`, `native-O1` (`stdout: d1 d2 `).
   - `tests/run/checker_limits/send_recursive_generic_box_ok.ax`: recursive `Node` through generic `Send` wrapper `MyBox<T>` — **FAIL (Finding 1, compiler stack overflow `-1073741571`)**.

7. **Full `taskgate.py` Run (inside `build-snap-T558n/`)**:
   - Command: `python tools/taskgate.py --task T558n --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal --cache-dir "D:\projects\compiler\new lang\_workspaces\artifacts\compiler-cache" -j 2 --json-out "D:\projects\compiler\new lang\_workspaces\artifacts\taskgate-T558n.json"`
   - Planned: 917 ids (own 12, affected 886, smoke 38; deduplicated), 35 under `selfhost/`
   - Smoke: seed=4087929281
   - Cache: `CACHED 0, miss 472, uncacheable 445, stored 456, dep_source exact, mismatch none`
   - `WEAK-NATIVE: 43 in the run; 0 in the task's own/changed tests`
   - `archcheck: clean (exit 0) archcheck: 292 files scanned, 0 violations`
   - `smoke-check (tests/smoke.list): OK; est. worst-case draw 92 s`
   - `memgate: PASS (exit 0, 11.8 s, milestone M2)`

### memgate (`tools/memgate.py`, corpus small, milestone M2)

| workload | arenas MiB (vs baseline) | heap_peak MiB | rss MB (vs baseline) | cap | status |
|---|---|---|---|---|---|
| b1_hello_O0 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.9 (-5.2 %) | rss_mb<=32 | PASS |
| b1_hello_O1 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 11.1 (-5.1 %) | rss_mb<=32 | PASS |
| b2_json_fmt_O1 | 13.28 (-0.4 %) | 24.69 (+0.5 %) | 37.6 (-2.6 %) | rss_mb<=64 | PASS |
| b3_intrinsic_ops_O1 | 17.63 (+0.2 %) | 45.85 (+0.2 %) | 58.1 (-1.5 %) | rss_mb<=128 | PASS |
| b4_gen_large_O1 | 8.34 (+1.5 %) | 27.40 (+1.7 %) | 52.0 (-13.8 %) | rss_mb<=192 | PASS |

MEMGATE PASS (5 workload(s))

   - `axtest: TOTAL 1485 PASS 1464 FAIL 4 SKIP 17 XFAIL 0 (exit 1)`
   - New failures outside baseline (both caused by Finding 1):
     - `run/checker_limits/send_recursive_generic_box_ok.ax` (`[interp]`, `[native]`, `[native-O1]` TIMEOUT at 10s; direct `check` crashes with `-1073741571` in 31s)
     - `link/dll/gnu_ld_run.test` (`1/1712 GNU ld cross-linked tests failed: checker_limits/send_recursive_generic_box_ok.ax: self build failed (rc=1)`)

---

## Round 1

### Summary
All Round 0 findings and notes are cleanly resolved. `taskgate.py` passes completely (`TOTAL 1485 PASS 1468 FAIL 0 SKIP 17 XFAIL 0`, `exit 0`) with `MEMGATE PASS`, `archcheck` clean, `HARNESS OK`, `WEAK-NATIVE 0` on own/changed tests, and byte-identical stage-2/stage-3 fixed-point binaries.

### Resolution of Round 0 Findings & Notes

1. **Finding 1 (`compiler/traits/solver.ax`) — RESOLVED**:
   - Audited `compiler/traits/solver.ax`: `auto_vis: mut_view<SmallU32List>` and `depth + 1` are now threaded cleanly through `type_satisfies_auto_trait_vis` -> `impl_bounds_satisfied` -> `satisfies_bound_depth` -> `type_satisfies_auto_trait_vis`.
   - Verified `SmallU32List` initialization and unconditional cleanup (`small_u32_free`) at all entry points (`type_satisfies_auto_trait`, `satisfies_bound`, `find_auto_trait_failure_reason`).
   - Verified `satisfies_bound_depth` fails closed (`false`) at `depth > 256` and `type_satisfies_auto_trait_vis` reuses the active coinductive `vis` set across `impl_bounds_satisfied`.
   - `run/checker_limits/send_recursive_generic_box_ok.ax` now passes in `0.8s` (all 3 modes: `interp`, `native`, `native-O1`), and `link/dll/gnu_ld_run.test` now passes (`194.7s`).

2. **Note 1 (`_workspaces/reports/T558n-report.md`) — RESOLVED**:
   - `compiler/mir/mir.ax:3733,4587` (`mp_parse_rvalue`, `mp_parse_terminator`, `op_count < 32`, `scount < 32`, harmless MIR text parser limits) are now documented in the In-Scope Audit Table of `_workspaces/reports/T558n-report.md`.

### Checks Performed & Evidence

1. **`taskctl.py changes T558n` & `harness_check.py`**:
   - `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T558n`: 0 `REFUSED` lines (35 files staged: 31 engineer files, 2 QA test files, 2 report files).
   - `python .claude/skills/axiom-tasks/scripts/harness_check.py` (in `build-snap-T558n/`): `HARNESS OK`.
   - Fixed-point binary verification (`build-snap-T558n/build/`): `sha256(axiomc2.exe) == sha256(axiomc3.exe) == 5A08056E2BF01FA4C2CF423FA89C6682B40F4FB63EEF58B107A46D27CC7B5679`.

2. **All `checker_limits` Tests (12 files / 22 legs)**:
   - All 5 `run/checker_limits/*.ax` (`drop_deep20.ax`, `drop_deep34_generic_ok.ax`, `drop_recursive_box_ok.ax`, `send_recursive_generic_box_ok.ax`, `send_recursive_ptr_ok.ax`) and all 7 `ui/checker_limits/*.ax` (`cap_reborrow18_conflict_err.ax`, `gen_deep14_view_err.ax`, `gen_state66_not_send_err.ax`, `gen_vars257_not_send_err.ax`, `gen_yield130_view_err.ax`, `send_deep40_err.ax`, `spawn_move66_err.ax`) passed cleanly in `taskgate.py` with `WEAK-NATIVE 0`.

3. **Full `taskgate.py` Run (inside `build-snap-T558n/`)**:
   - Command: `python tools/taskgate.py --task T558n --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal --cache-dir "D:\projects\compiler\new lang\_workspaces\artifacts\compiler-cache" -j 2 --json-out "D:\projects\compiler\new lang\_workspaces\artifacts\taskgate-T558n.json"`
   - Planned: 917 ids (own 12, affected 886, smoke 38; deduplicated), 35 under `selfhost/`
   - Unmatched changed files: none; deferred to periodic full run: 18 ids
   - Smoke: seed=4087929281
   - Cache: `CACHED 0, miss 472, uncacheable 445, stored 456, dep_source exact, verification sample seed=None n=0 of 0 hits, mismatch none, rejected {}, producer snapshot`
   - `WEAK-NATIVE: 43 in the run; 0 in the task's own/changed tests`
   - `Baseline: BASELINE OK`, `Failing ids: none`
   - `archcheck: clean (exit 0) archcheck: 292 files scanned, 0 violations`
   - `smoke-check (tests/smoke.list): OK; est. worst-case draw 73 s`
   - `memgate: PASS (exit 0, 8.5 s, milestone M2)`

### memgate (`tools/memgate.py`, corpus small, milestone M2)

| workload | arenas MiB (vs baseline) | heap_peak MiB | rss MB (vs baseline) | cap | status |
|---|---|---|---|---|---|
| b1_hello_O0 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.9 (-5.2 %) | rss_mb<=32 | PASS |
| b1_hello_O1 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 11.1 (-5.1 %) | rss_mb<=32 | PASS |
| b2_json_fmt_O1 | 13.28 (-0.4 %) | 24.69 (+0.5 %) | 37.6 (-2.6 %) | rss_mb<=64 | PASS |
| b3_intrinsic_ops_O1 | 17.63 (+0.2 %) | 45.85 (+0.2 %) | 58.1 (-1.5 %) | rss_mb<=128 | PASS |
| b4_gen_large_O1 | 8.34 (+1.5 %) | 27.40 (+1.7 %) | 52.1 (-13.6 %) | rss_mb<=192 | PASS |

MEMGATE PASS (5 workload(s))

   - `axtest: TOTAL 1485 PASS 1468 FAIL 0 SKIP 17 XFAIL 0 (exit 0)`
   - `TASKGATE T558n exit=0`

---

## Files changed

- tests/run/checker_limits/drop_recursive_box_ok.ax
- tests/run/checker_limits/send_recursive_generic_box_ok.ax

VERDICT: PASS round=1
