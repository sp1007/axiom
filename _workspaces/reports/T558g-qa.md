# T558g QA Report — E14.2 — Native `len(x)` of an array payload of an enum

## Round 0

### Checks performed & evidence

1. **Change scope (`taskctl.py changes T558g`)**:
   - Exit 0, no `REFUSED` lines.
   - Staged set from report: `_workspaces/reports/T558g-report.md`, `compiler/lir/builder.ax`, `tests/run/derive_bodies/guard_places.ax`, `tests/run/enum_payload_len/enum_payload_len.ax`.
   - QA also added `tests/run/enum_payload_len/adversarial.ax` in the main tree and refreshed `build-snap-T558g/` (bundles regenerated: 47 generator(s), 163 file(s), 36.0s).

2. **Code review (`compiler/lir/builder.ax` & `tests/run/derive_bodies/guard_places.ax`)**:
   - `MIR_RVALUE_LEN` (lines 4545–4598) validates all projection kinds (`MIR_PROJ_DEREF`, `MIR_PROJ_FIELD`, `MIR_PROJ_INDEX`, `MIR_PROJ_DOWNCAST`, `MIR_PROJ_SUB_SLICE`); any other projection sets `b.has_ice = true` instead of silently returning `0`.
   - Replaces the manual projection walk with `get_place_type(mut_view(*b), view(rv.place))`, which tracks `current_variant` across `MIR_PROJ_DOWNCAST` → `MIR_PROJ_FIELD` for `TY_ENUM` and handles struct/tuple/coroutine/closure fields, index, sub-slice, deref, and combinations.
   - `TY_ARRAY` emits constant `(*t).array_len`; `TY_VIEW`/`TY_MUT_VIEW`/`TY_STR` load fat-pointer length at offset `+8`; `TY_SLICE` loads fat-pointer length at offset `+8` from the base place when the last projection is `MIR_PROJ_DEREF`, and sets `b.has_ice = true` otherwise.
   - Any other/unhandled type kind (`t == 0` or unknown kind) sets `b.has_ice = true` instead of returning `0`.
   - `tests/run/derive_bodies/guard_places.ax` line 145 changed from `len(x) < 100` to `len(x) == 2`, checking the value as well as the drops.
   - Verified prebuilt snapshot compiler hashes: `sha256(build-snap-T558g/build/axiomc2.exe) == sha256(build-snap-T558g/build/axiomc3_O1.exe) == bb293a521b204def876f550c078cfa6578aaa80b54fe443bd4c0497fcb2718ea`.

3. **Adversarial test added (`tests/run/enum_payload_len/adversarial.ax`)**:
   - Covers `mut_view<[i32]>` payload (guard & arm), `str` payload (owned & through `view<Outer>`, guard & arm), nested slice payload, matching through `mut_view<Outer>` for array and slice payloads, and deeply nested projections (enum → struct → enum → array / str).
   - Initial draft used `len(*s)` on a `view<[i32]>`, which failed typechecking in all modes (`AX_TYPE_MISMATCH`); updated to valid Axiom syntax (`len(s)`).

4. **Independent mutation proof (against unfixed HEAD compiler)**:
   - Command (from `build-snap-T558g/`):
     `python tools/axtest.py --compiler "..\_workspaces\artifacts\compiler-cache\axiomc2_O1_7f04116b90fac46f.exe" --no-cache -j 2 run/enum_payload_len run/derive_bodies/guard_places.ax`
   - Result: `TOTAL 9 PASS 3 FAIL 6 SKIP 0 XFAIL 0`
     - All 3 `interp` runs PASS.
     - `run/derive_bodies/guard_places.ax` `[native]` & `[native-O1]` FAIL (`len: T` vs `len: F`).
     - `run/enum_payload_len/enum_payload_len.ax` `[native]` & `[native-O1]` FAIL (`arr3_guard=3` vs `BAD_OWNED_ARR`).
     - `run/enum_payload_len/adversarial.ax` `[native]` & `[native-O1]` FAIL (`mv_guard=3` vs `BAD_MV\nBAD_STR_O...`).

5. **Full `taskgate.py` in `build-snap-T558g/`**:
   - Command:
     `python tools/taskgate.py --task T558g --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --cache-dir "D:\projects\compiler\new lang\_workspaces\artifacts\compiler-cache" --json-out "D:\projects\compiler\new lang\_workspaces\artifacts\taskgate-T558g.json"`
   - Result: `TOTAL 545 PASS 533 FAIL 1 SKIP 11 XFAIL 0` (exit 1)
   - `WEAK-NATIVE: 0 in the run; 0 in the task's own/changed tests`
   - `archcheck: clean (exit 0) archcheck: 292 files scanned, 0 violations`
   - `smoke-check (tests/smoke.list): OK; est. worst-case draw 68 s`
   - `memgate: PASS (exit 0, 8.2 s, milestone M2)` (all 5 workloads PASS)

### memgate (`tools/memgate.py`, corpus small, milestone M2)

| workload | arenas MiB (vs baseline) | heap_peak MiB | rss MB (vs baseline) | cap | status |
|---|---|---|---|---|---|
| b1_hello_O0 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.8 (-6.1 %) | rss_mb<=32 | PASS |
| b1_hello_O1 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 11.0 (-6.0 %) | rss_mb<=32 | PASS |
| b2_json_fmt_O1 | 13.28 (-0.4 %) | 24.69 (+0.5 %) | 37.6 (-2.6 %) | rss_mb<=64 | PASS |
| b3_intrinsic_ops_O1 | 17.63 (+0.2 %) | 45.85 (+0.2 %) | 58.0 (-1.7 %) | rss_mb<=128 | PASS |
| b4_gen_large_O1 | 8.34 (+1.5 %) | 27.40 (+1.7 %) | 52.0 (-13.8 %) | rss_mb<=192 | PASS |

6. **Investigation of single `taskgate.py` failure (`selfhost/lir/qa_lir_from_ax.ax`)**:
   - In the concurrent `-j 2` run alongside `link/dll/gnu_ld_run.test` (258.6s), `selfhost/lir/qa_lir_from_ax.ax [native]` crashed with `exit 4294967295; axiom0 build died with status 4294967295`.
   - Re-run standalone in `build-snap-T558g/`:
     `python tools/axtest.py --compiler build/axiomc2.exe --no-cache -j 1 selfhost/lir/qa_lir_from_ax.ax`
   - Result: `TOTAL 3 PASS 3 FAIL 0 SKIP 0 XFAIL 0` (Duration: 3m0s, `WEAK-NATIVE 0`).
   - Transient resource/concurrency crash under `-j 2` memory pressure, not a T558g regression.

7. **Environment notes**:
   - `python .claude/skills/axiom-tasks/scripts/harness_check.py` hung >60s twice in this environment and was cancelled; T558g does not touch `bootstrap/axiom0/`, `docs/`, or any harness file.

### Findings
- None blocking. All acceptance criteria are met.

### Follow-ups (non-blocking)
- Note: `MIR_RVALUE_LEN` on a `TY_SLICE` whose final projection is not `MIR_PROJ_DEREF` (e.g., an unusual direct `MIR_PROJ_SUB_SLICE` rvalue without materialising a view) triggers `b.has_ice = true` rather than silent `0`, which satisfies the acceptance criterion.

## Files changed
- tests/run/enum_payload_len/adversarial.ax

VERDICT: PASS round=0
