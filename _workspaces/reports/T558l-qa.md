# T558l QA Report

## Round 0

### Scope & Protocol Checks
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T558l`: exit 0, 0 `REFUSED` lines (27 engineer files + 4 QA tests + `_workspaces/reports/T558l-qa.md`).
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK` (exit 0).
- `python tools/archcheck.py` (in `build-snap-T558l/`): `archcheck: 292 files scanned, 0 violations` (exit 0).
- Snapshot `build-snap-T558l/build/axiomc2.exe`: pre-built against HEAD `864fe30` + T558l with `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`.

### Acceptance Criteria Verification
1. **Direct `build/axiomc2.exe check` on `tests/ui/array_move/*_err.ax` (16 engineer tests + 3 QA tests):**
   - Every test exits 1 with `error[AX_MOVE_OUT_OF_PLACE]: cannot move out of `<place>`, which is behind an array index` and exact place formatting (`a[0]`, `a[i]`, `c[0]`, `c[0].u`, `m[0]`, `s.a[0]`, etc.).
   - Help text suggests only valid forms today (`read it through \`view(<place>)\` or copy it with \`<place>.clone()\``); no unimplemented `let [x, y] = a` suggestion.
2. **`tests/run/array_move/` drop counts & native evidence:**
   - All 7 run tests (`async_cancelled_future.ax`, `async_valid_moves.ax`, `iter_by_value.ax`, `unwind_drops.ax`, `valid_reads_and_box.ax`, `whole_move_plain.ax`, `qa_generic_copy_and_partial_move.ax`) verify exact drop count `1` per element across `interp`, `native`, `native-O1`, `0 WEAK-NATIVE`.
   - **Native-evidence mutation spot-proof** (in `build-snap-T558l/` only, restored afterwards):
     - Mutated `tests/run/array_move/whole_move_plain.ax` (`print("ok")` -> `print("MUTATED")`) and ran `python tools/axtest.py --compiler build/axiomc2.exe --no-cache run/array_move/whole_move_plain.ax`: `TOTAL 3 PASS 0 FAIL 3 SKIP 0 XFAIL 0` (`interp`, `native`, `native-O1` all failed on stdout mismatch `ok` vs `MUTATED`, `WEAK-NATIVE 0`).
     - Restored file and re-ran: `TOTAL 3 PASS 3 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`.
3. **Legacy UI tests & parked T558i repros:**
   - `tests/ui/closure_capture/element_err.ax`: `error[AX_MOVE_OUT_OF_PLACE]: cannot move out of \`cs[0]\`, which is behind an array index` (`view(cs[0])` / `cs[0].clone()`), exit 1.
   - `tests/ui/own_index_moved/qa_explicit_drop_then_index_write.ax`: `error[AX_MOVE_OUT_OF_PLACE]: cannot move out of \`ds[0]\`, which is behind an array index` (`view(ds[0])` / `ds[0].clone()`), exit 1.
   - `_workspaces/parked/T558i-findings/A_arr_plain.ax`: `AX_MOVE_OUT_OF_PLACE` on `a[0]`, exit 1.
   - `_workspaces/parked/T558i-findings/A_async_arr_plain.ax`: `AX_MOVE_OUT_OF_PLACE` on `c[0]`, exit 1.
   - `_workspaces/parked/T558i-findings/a_async_arr.ax`: `AX_MOVE_OUT_OF_PLACE` on `c[0]`, exit 1.
4. **Full `taskgate.py` & `memgate` (run inside `build-snap-T558l/`):**
   - Command: `python tools/taskgate.py --task T558l --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --cache-dir "D:\projects\compiler\new lang\_workspaces\artifacts\axtest-cache" --json-out _workspaces/artifacts/taskgate-T558l.json`
   - Planned: 330 ids (own 24, affected 293, smoke 37; deduplicated), 37 under `selfhost/`.
   - Cache: `CACHED 0, miss 215, uncacheable 115, stored 212, dep_source exact, mismatch none`.
   - `WEAK-NATIVE: 30 in the run; 0 in the task's own/changed tests`.
   - `Baseline: BASELINE OK`, `Failing ids: none`.
   - `archcheck: clean (exit 0) archcheck: 292 files scanned, 0 violations`.
   - `smoke-check (tests/smoke.list): OK; est. worst-case draw 74 s`.
   - `axtest: TOTAL 451 PASS 449 FAIL 0 SKIP 2 XFAIL 0 (exit 0)`.
   - `TASKGATE T558l exit=0`.

### memgate (`tools/memgate.py`, corpus small, milestone M2)

| workload | arenas MiB (vs baseline) | heap_peak MiB | rss MB (vs baseline) | cap | status |
|---|---|---|---|---|---|
| b1_hello_O0 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.7 (-7.0 %) | rss_mb<=32 | PASS |
| b1_hello_O1 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.9 (-6.8 %) | rss_mb<=32 | PASS |
| b2_json_fmt_O1 | 13.28 (-0.4 %) | 24.69 (+0.5 %) | 37.4 (-3.1 %) | rss_mb<=64 | PASS |
| b3_intrinsic_ops_O1 | 17.63 (+0.2 %) | 45.85 (+0.2 %) | 58.0 (-1.7 %) | rss_mb<=128 | PASS |
| b4_gen_large_O1 | 8.34 (+1.5 %) | 27.40 (+1.7 %) | 51.9 (-13.9 %) | rss_mb<=192 | PASS |

MEMGATE PASS (5 workload(s))

### Adversarial Tests Added (QA)
- `tests/ui/array_move/qa_nested_array_move_err.ax`: moving an inner `[2]R` out of a 2D array `m[0]` (`TY_ARRAY` drop recursion + `m[0]` formatting).
- `tests/ui/array_move/qa_struct_array_elem_err.ax`: moving an element out of an array inside a struct `s.a[0]` (`FIELD -> INDEX` place formatting).
- `tests/ui/array_move/qa_closure_body_index_move_err.ax`: moving a droppable element out of an array inside a closure body (`a[0]` formatting + closure MIR checking).
- `tests/run/array_move/qa_generic_copy_and_partial_move.ax`: generic `take_first<i32>` remains accepted for `Copy` elements + 2D array element replacement drops old element and preserves exact drop counts across `interp`, `native`, `native-O1`.

### Follow-ups
- **Generic `TY_PARAM` in `check` vs `run`/`build` (T594):** In an uninstantiated generic function `fn take_first<T>(a: [2]T) -> T { a[0] }` without a `Copy` bound, `mir_type_needs_drop(TY_PARAM)` is `false` so `axiomc2 check` accepts `take_first<R>([mk(1), mk(2)])`, whereas `axiomc2 run`/`build` monomorphize `take_first<R>` and reject it with `AX_MOVE_OUT_OF_PLACE` (no double-drop/leak is possible). Once T594 widens `AX_MOVE_OUT_OF_PLACE` from `mir_type_needs_drop` to `!type_is_copy`, `TY_PARAM` without `Copy` will also be rejected in `check` at the generic template level (matching `AX_MOVE_USE_AFTER_MOVE`).

### Findings
None.

## Files changed
- tests/ui/array_move/qa_nested_array_move_err.ax
- tests/ui/array_move/qa_struct_array_elem_err.ax
- tests/ui/array_move/qa_closure_body_index_move_err.ax
- tests/run/array_move/qa_generic_copy_and_partial_move.ax

VERDICT: PASS round=0
