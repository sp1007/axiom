# T558r QA Report

## Round 0

### Gate summary
- **Task:** `T558r` — E14.2 — `w = step(w)` in a closure can be called often and passed as `FnMut`
- **Snapshot:** `build-snap-T558r/` (HEAD `bb0a5f6` + T558r changes)
- **Result:** **FAIL** — 3 soundness / regression findings discovered via adversarial audit and repro tests (all 3 reproduce against Stage-3 `build/axiomc2.exe`).

### Checks performed & evidence

1. **`taskctl.py changes T558r`** (from repo root):
   - Exit 0, 0 `REFUSED` lines (27 files staged matching `T558r-report.md`).
2. **Stage-3 clean rebuild in snapshot** (`python tools/build_axiomc.py --stage 3 --out build --cache-dir ..\_workspaces\artifacts\compiler-cache`):
   - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == e4e7363b5e0d782efa2be58260df01bb7d05eb8ba284b279119c7386d6e5ed8d` (9,790,976 bytes, `peak_ws=972.0MB`)
   - `STAGE0-GUARD OK: axiomc1 and B produced byte-identical .exe on 7 smoke program(s) (O1, incl. Xin chào thế giới)`
   - `BUILD-AXIOMC OK`
   - Note: reduced stage-1 bundle hit `axiomc1: stage-1 stub reached #00457` and fell back to the full bundle automatically (informational; not a T558r FAIL).
3. **Full `taskgate.py` in `build-snap-T558r/`** (`python tools/taskgate.py --task T558r --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --json-out ..\_workspaces\artifacts\taskgate-T558r.json`):
   - Exit 0 (`TASKGATE T558r exit=0`)
   - `axtest: TOTAL 1156 PASS 1151 FAIL 0 SKIP 5 XFAIL 0`
   - `WEAK-NATIVE: 43 in the run; 0 in the task's own/changed tests`
   - `Baseline: BASELINE OK`, `Failing ids: none`
   - `archcheck: clean (exit 0) archcheck: 293 files scanned, 0 violations`
   - `smoke-check (tests/smoke.list): OK; est. worst-case draw 70 s`
   - `memgate: PASS (exit 0, 11.0 s, milestone M2)`:

### memgate (`tools/memgate.py`, corpus small, milestone M2)

| workload | arenas MiB (vs baseline) | heap_peak MiB | rss MB (vs baseline) | cap | status |
|---|---|---|---|---|---|
| b1_hello_O0 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.4 (-9.6 %) | rss_mb<=32 | PASS |
| b1_hello_O1 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.6 (-9.4 %) | rss_mb<=32 | PASS |
| b2_json_fmt_O1 | 13.31 (-0.2 %) | 24.69 (+0.5 %) | 37.1 (-3.9 %) | rss_mb<=64 | PASS |
| b3_intrinsic_ops_O1 | 17.63 (+0.2 %) | 45.85 (+0.2 %) | 57.6 (-2.4 %) | rss_mb<=128 | PASS |
| b4_gen_large_O1 | 8.34 (+1.5 %) | 27.07 (+0.5 %) | 51.0 (-15.4 %) | rss_mb<=192 | PASS |

MEMGATE PASS (5 workload(s))

4. **`harness_check.py`** (`python .claude/skills/axiom-tasks/scripts/harness_check.py` inside `build-snap-T558r/`):
   - Exit 0, `HARNESS OK`.
5. **No `stay_closure` escape-list**:
   - `Select-String -Path (Get-ChildItem -Recurse compiler -Filter *.ax) -Pattern "stay_closure"` → 0 matches.
   - Verified `capture_set_trial` in `compiler/own/unsafe.ax` always calls `drop_needs_cache_reset` and `refill_check_fn` resets `once_clean` and `esc_no_view_ty`.
6. **8 tar tests from `_workspaces/parked/T558i-round2/new-files.tar`**:
   - Byte-for-byte identical (`EXACT_MATCH=True`) for all 8: `refill_arg.ax`, `refill_fn_mut.ax`, `refill_fn_mut_send.ax`, `refill_in_thread.ax`, `refill_paths.ax`, `refill_stays.ax`, `qa_fn_mut_refill.ax`, `unwind_first_abort.ax`; all PASS in `taskgate`.
   - `refill_owned_err.ax` converted to `tests/run/closure_capture/refill_owned.ax` (`stdout: d1 d2 5 end d3 `) and PASSES.
7. **Native-evidence spot-proof** (step 4a):
   - Mutated `stdout:` in `build-snap-T558r/tests/run/closure_capture/refill_owned.ax` to `WRONG `, ran `python tools/axtest.py --compiler build/axiomc2.exe --no-cache run/closure_capture/refill_owned.ax` → `TOTAL 3 PASS 0 FAIL 3` (`interp`, `native`, `native-O1` all failed with `stdout differs at byte 0`), then restored.
8. **80-closure compile time**:
   - `perf80.ax` (80 refilling closures, no conflict): `0.230 s` (< 3 s limit), `rc=0`.
   - `perfc80.ax` (80 refilling closures, 1 conflict): `0.395 s` (< 10 s limit), `rc=1`.
9. **Adversarial probes that PASSED**:
   - Partial refill in `if` branch → refused (`AX_MOVE_USE_AFTER_MOVE`).
   - Partial refill in `match` arm → refused (`AX_MOVE_USE_AFTER_MOVE`).
   - Early `return` between move and refill → refused (`AX_MOVE_USE_AFTER_MOVE`).
   - `--panic unwind` with potentially-panicking call between move and refill → refused (`AX_MOVE_USE_AFTER_MOVE`).
   - Two overlapping refilling closures capturing the same `mut w` → refused (`AX_MOVE_USE_AFTER_MOVE`).
   - Active `view(w)` overlapping a refilling closure → refused (`AX_CAP_OUTLIVES_OWNER`).
   - `Drop` of local holding `view(w)` overlapping a refilling closure → refused (`AX_CAP_OUTLIVES_OWNER`).
   - Refilling closure sent through `channel_bounded` and called twice on receiver → refused (`AX_MOVE_USE_AFTER_MOVE`, added as `tests/ui/closure_capture/qa_refill_channel_send_err.ax`).
   - Refilling closure stored in struct / returned from block / nested closure returned → refused (`AX_MOVE_USE_AFTER_MOVE`).
   - `async fn` returning a `TY_COROUTINE` capturing a refilling closure that outlives `w` → refused (`AX_CAP_OUTLIVES_OWNER`).
   - Sequential non-overlapping refilling closures on the same `mut w` → accepted (`rc=0`).

---

### Findings (FAIL)

#### F1 — Soundness: Refilling closure (and plain view closure) can be held live across `.await` inside an `async fn`
- **Locations:**
  - `compiler/verify/verifier.ax:3733-3786` (`verify_type_contains_view`) — handles `TY_VIEW`, `TY_MUT_VIEW`, `TY_ARRAY`, `TY_SLICE`, `TY_TUPLE`, `TY_STRUCT`, `TY_COROUTINE`, `TY_ENUM`, but **omits `TY_CLOSURE`** completely!
  - `compiler/own/cap.ax:3503-3535` (`capa_check_suspend`) — only checks whether `t.drop_place.local.v` (the awaited future itself) holds an active capability; it does NOT check other locals holding active capabilities across `MIR_TERM_SUSPEND`, so `refill_check_fn` (which runs `own_check`, not `verifier.ax`) never detects that `c` holds a view across `.await` and never reverts `c` to `CAP_MOVE`.
- **Expected (ADR-0070 D5 & T558r Acceptance):**
  - Holding a view-capturing closure (both `|| w.x` and a trial-lowered refilling closure `|| { w = step(w); w.x }`) live across `.await` creates a self-referential pointer inside the coroutine state machine and MUST be rejected (`AX_ASYNC_VIEW_ACROSS_AWAIT` for plain view closures; reverted to `CAP_MOVE` and rejected with `AX_MOVE_USE_AFTER_MOVE` at the second call for refilling closures).
- **Actual:**
  - Both `refill_across_await()` and `view_across_await()` compile and link cleanly (`axiomc2.exe check` returns 0, `axiomc2.exe build` returns 0).
- **Repro:** `tests/ui/closure_capture/qa_refill_async_hold_err.ax`.
- **Fix direction:** Add `TY_CLOSURE` capture inspection to `verify_type_contains_view` (and check all active capabilities whose holder is live across `MIR_TERM_SUSPEND` in `capa_check_suspend` so `refill_check_fn` catches it during trial lowering and reverts to `CAP_MOVE`).

#### F2 — Soundness: Refilling closure passed to a generic `async fn` without `.await`, then awaited directly or through a struct field, is accepted
- **Locations:**
  - `compiler/own/init.ax:3484-3504` (`rv_term_call_roots`) — the pre-monomorphization fallback only fires when `rv_type_has_param(thir, (*ft).ret_type.v)` is true. For `async fn no_await<F: FnMut<i32>>(f: F) -> i32`, `(*ft).ret_type` is `TY_COROUTINE` (whose return type is `i32`, not `TY_PARAM`), so it falls through to `rv_call_roots`, where `(*ft).param_types[0]` is `TY_PARAM` and `own_type_has_view(thir, TY_PARAM, false)` is `false` → returns `0u64` (no borrowed root!).
  - `compiler/own/cap.ax:3513` (`capa_check_suspend`) — `if t.drop_place.proj_count != 0 { return; }` skips projected places such as `h.f.await` (`Holder { f: no_await(c) }; h.f.await`).
  - Furthermore, even for direct `no_await(c).await` (`proj_count == 0`), both `check` AND `build` (post-monomorphization!) return 0, indicating that at `MIR_TERM_SUSPEND` the awaited future local `fut_l` does not have an active capability bit set in `bits` (likely because the future's last use is the `SUSPEND` terminator itself / NLL liveness or `rv_call_roots` not attaching a capability to `fut_l`).
- **Expected (ADR-0070 D5):**
  - An awaited future that captures a view of a local of the `async fn` (whether awaited directly as `no_await(c).await` or through a struct field `h.f.await`, and whether the closure is `|| w.x` or a refilling closure) cannot hold a view across `.await`. For the refilling closure, the trial must fail, revert to `CAP_MOVE`, and reject `no_await(c)` with `AX_TRAIT_UNSATISFIED_BOUND`.
- **Actual:**
  - `direct_await()` (`no_await(c).await`) and `field_await()` (`let h = Holder { f: no_await(c) }; h.f.await`) both compile and link cleanly (`check` rc=0, `build` rc=0) for both refilling closures and plain `|| w.x` closures.
- **Repro:** `tests/ui/closure_capture/qa_refill_async_no_await_err.ax`.
- **Fix direction:**
  1. In `rv_term_call_roots`, trigger the operand-type fallback whenever `is_coro` (or `own_type_has_view` of `dty`) and any parameter type in `inst_v` contains `TY_PARAM`.
  2. In `capa_check_suspend`, remove the `proj_count != 0` early return (check `t.drop_place.local.v` regardless of projections) and ensure the awaited future's capability is live at `MIR_TERM_SUSPEND` (not killed before `capa_visit_term` inspects it).

#### F3 — Regression / Type soundness: Struct-level `F: FnMut` bound is bypassed by non-refilling `CAP_MOVE` closures that assign to a captured variable
- **Locations:**
  - `compiler/traits/solver.ax:2533-2538` (`satisfies_callable_bound`) — leaves `FnMut` open during typeck whenever `!ti.captures_final && (*p).is_mut`.
  - `compiler/own/unsafe.ax:4860-4875` (`copy_req_check_use` / `once_check_use`) — only re-checks callable bounds on `HIR_ITEM_FN` calls, NOT on struct/enum instantiations (`HIR_EXPR_STRUCT`) or other generic type uses.
- **Expected:**
  - `struct Boxed<F: FnMut<i32>> { f: F }` instantiated as `Boxed { f: c }` where `c` is a non-refilling `CAP_MOVE` closure (`let r = consume(w); if false { w = R { x: 0 }; } r`) MUST be rejected with `AX_TRAIT_UNSATISFIED_BOUND`, just as it was before T558r (and just as `|| consume(w)` without the dead assignment is rejected today).
- **Actual:**
  - `Boxed { f: c }` compiles and links cleanly (`check` rc=0, `build` rc=0) even though `c` is `CAP_MOVE` and does NOT implement `FnMut<i32>`.
- **Repro:** `tests/ui/closure_capture/qa_struct_fnmut_bound_err.ax`.
- **Fix direction:** Re-check struct/enum generic bounds (and any other generic type-instantiation site where `satisfies_callable_bound` could have answered `true` while `!ti.captures_final`) in `unsafe_check` after `captures_final = true` (including during `refill_check_fn`).

---

## Round 1

### Gate summary
- **Task:** `T558r` — E14.2 — `w = step(w)` in a closure can be called often and passed as `FnMut`
- **Snapshot:** `build-snap-T558r/` (HEAD `7b812eba` + T558r Round 1 changes, incl. all 4 Round 0 QA tests)
- **Result:** **PASS** — All 3 Round 0 soundness findings (F1, F2, F3) are cleanly fixed and verified; full `taskgate.py`, `memgate`, `archcheck`, `harness_check.py`, `taskctl.py changes T558r`, and Stage-3 fixed-point build all pass with 0 findings.

### Verification of Round 0 findings (F1, F2, F3)

1. **F1 (`qa_refill_async_hold_err.ax`) — FIXED:**
   - Audited `compiler/own/cap.ax` (`capa_check_suspend`): iterates all active capability bits at `MIR_TERM_SUSPEND` and rejects any capability whose holder is the awaited future (`fut_l`), live after `.await` (`capa_live_after`), or a live `Drop` guard (`cap_guard_live`) with `AX_ASYNC_VIEW_ACROSS_AWAIT`.
   - Audited `compiler/own/unsafe.ax` (`unsafe_check`): runs `refill_check_body` on `async fn` items and `async` impl methods containing `.await` (isolating `sink.errors` per function so multiple `async fn`s in a file all report diagnostics).
   - Audited edits to `tests/run/closure_capture/in_async.ax` and `tests/run/closure_capture/caps_81_paths.ax`: both were legitimate pre-existing tests that previously created a view-capturing closure before `.await` and called it after `.await` (now properly rejected). `in_async.ax` still tests an owned move closure (`|| w`) live across `.await` and a view closure (`|| u.x`) between awaits; `caps_81_paths.ax` still tests 79 view captures + 1 move capture before `.await`.
   - Adversarial probe (`p1_f1_guard.ax` — `Drop` guard holding `|| w.x` across `.await`, never used after `.await`, only dropped at scope end): rejected with `AX_ASYNC_VIEW_ACROSS_AWAIT` (`rc=1`).
2. **F2 (`qa_refill_async_no_await_err.ax`) — FIXED:**
   - Audited `compiler/own/init.ax` (`rv_term_call_roots`, `own_mark_returned_view_calls`) and `compiler/own/cap.ax` (`capa_check_suspend`): triggers operand-type root fallback whenever `inst_v` returns `TY_COROUTINE`, propagates view capabilities through projected `USE`/`AGGREGATE` operands of `TY_COROUTINE` type (`Holder { f: no_await(c) }`), and checks projected awaits (`h.f.await`) against `t.drop_place.local.v`.
   - Adversarial probe (`p2_f2_plain.ax` — plain `|| w.x` closure passed to generic `async fn no_await` and awaited both directly and via `h.f.await`): both rejected with `AX_ASYNC_VIEW_ACROSS_AWAIT` (`2 errors, rc=1`).
3. **F3 (`qa_struct_fnmut_bound_err.ax`) — FIXED:**
   - Audited `compiler/own/unsafe.ax` (`once_check_type_bounds`): re-checks callable bounds (both inline bounds and `where` clauses) on generic `TY_STRUCT` / `TY_ENUM` instantiations at `HIR_EXPR_STRUCT`, `HIR_EXPR_CALL`, and `HIR_EXPR_METHOD_CALL` once `captures_final == true`.
   - Adversarial probes (`p3a_enum.ax` generic enum variant `BoxedE.A(c)`, `p3b_where.ax` `where F: FnMut<i32>` struct, `p3c_tuple.ax` tuple struct `BoxedT(c)`): all 3 rejected with `AX_TRAIT_UNSATISFIED_BOUND` (`rc=1`).

### Checks performed & evidence

1. **`taskctl.py changes T558r`** (from repo root):
   - Exit 0, 0 `REFUSED` lines (34 staged paths matching `T558r-report.md` + `T558r-qa.md`).
2. **Stage-3 clean rebuild in snapshot** (`python tools/build_axiomc.py --stage 3 --out build --cache-dir ..\_workspaces\artifacts\compiler-cache`):
   - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 963d67f43be3f0e49f30930b83795e9324e82d191b3b5fb8ea122339f94a535f` (9,807,872 bytes, `peak_ws=972.3MB`)
   - `STAGE0-GUARD OK: axiomc1 and B produced byte-identical .exe on 7 smoke program(s) (O1, incl. Xin chào thế giới)`
   - `BUILD-AXIOMC OK`
3. **Full `taskgate.py` in `build-snap-T558r/`** (`python tools/taskgate.py --task T558r --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --json-out ..\_workspaces\artifacts\taskgate-T558r.json`):
   - Exit 0 (`TASKGATE T558r exit=0`)
   - Planned: `685 ids (own 181, affected 564, smoke 38; deduplicated), 26 under selfhost/`
   - `Smoke: seed=837646795`
   - `axtest: TOTAL 1156 PASS 1151 FAIL 0 SKIP 5 XFAIL 0` (exit 0)
   - `WEAK-NATIVE: 42 in the run; 0 in the task's own/changed tests`
   - `Baseline: BASELINE OK`, `Failing ids: none`
   - `archcheck: clean (exit 0) archcheck: 293 files scanned, 0 violations`
   - `smoke-check (tests/smoke.list): OK; est. worst-case draw 70 s`
   - `memgate: PASS (exit 0, 35.9 s, milestone M2)`:

### memgate (`tools/memgate.py`, corpus small, milestone M2)

| workload | arenas MiB (vs baseline) | heap_peak MiB | rss MB (vs baseline) | cap | status |
|---|---|---|---|---|---|
| b1_hello_O0 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.4 (-9.6 %) | rss_mb<=32 | PASS |
| b1_hello_O1 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.6 (-9.4 %) | rss_mb<=32 | PASS |
| b2_json_fmt_O1 | 13.31 (-0.2 %) | 24.69 (+0.5 %) | 37.1 (-3.9 %) | rss_mb<=64 | PASS |
| b3_intrinsic_ops_O1 | 17.63 (+0.2 %) | 45.85 (+0.2 %) | 57.6 (-2.4 %) | rss_mb<=128 | PASS |
| b4_gen_large_O1 | 8.34 (+1.5 %) | 27.07 (+0.5 %) | 51.1 (-15.3 %) | rss_mb<=192 | PASS |

MEMGATE PASS (5 workload(s))

4. **`harness_check.py`** (`python .claude/skills/axiom-tasks/scripts/harness_check.py` inside `build-snap-T558r/`):
   - Exit 0, `HARNESS OK`.
5. **Native-evidence spot-proof (Round 1 touched run test)**:
   - Mutated `stdout:` in `build-snap-T558r/tests/run/closure_capture/in_async.ax` to `WRONG `, ran `python tools/axtest.py --compiler build/axiomc2.exe -j 1 --no-cache run/closure_capture/in_async.ax` → `TOTAL 3 PASS 0 FAIL 3` (`interp`, `native`, `native-O1` all failed with `stdout differs at byte 0`), then restored.

---

## Files changed

- tests/ui/closure_capture/qa_refill_async_hold_err.ax
- tests/ui/closure_capture/qa_refill_async_no_await_err.ax
- tests/ui/closure_capture/qa_refill_channel_send_err.ax
- tests/ui/closure_capture/qa_struct_fnmut_bound_err.ax

VERDICT: PASS round=1
